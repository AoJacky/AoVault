# MCU 端 EnDat3 接口设计方案

> 分析对象：`C:\szy\01_CodeSpace\E550\Mars_Servo_SW`（分支 `dev_endat3Spd`）
> 对应 FPGA：`dev_Endat3`，当前配置为 23bit 位置、`clk_rxtx=200MHz`、`clk_sys=100MHz`、波特率 12.5MHz。
> 日期：2026-11-04

---

## 1. 结论

1. **EnDat3 协议由 FPGA 实现，MCU 不需要再实现 EnDat3 协议栈**，只需要一个薄适配层，把 FPGA 反馈寄存器映射到现有 `ENC` 框架。
2. 现有 MCU 的 `ENC` / `ENC_Feedback` / `ENC_Fault` 框架可以直接复用：
   - 位置单位已经是 23bit（`u32EncRes = 2^23`）；
   - 速度换算 `SpeedScl = 1,966,080` 已经由 `FPGA_Init.c` 按 `u32EncRes` 自动计算；
   - `MecAng` / `ElecAng` 由 FPGA 计算，MCU 不需要改算法。
3. 当前主要缺口不在 MCU 算法，而在 **FPGA 反馈寄存器的协议/状态映射**：
   - `EncProtocol`（0x135）在 FPGA 顶层未连接，MCU 读到 0；
   - `EncState` 只反映 `AbsCommErr`（主要是 CRC 相关）；`EncErr` 虽然带 HPF 状态位，但位语义按 SmartAbs 定义，PHY / Watchdog / Strobe 错误不可见；
   - `EncId` 恒为 0，不能用于编码器类型识别；
   - `WriteReg1.v` 不再强制 0x026 的 bit15；由 MCU 在 EnDat3 协议和编码器类型同时匹配时下发 bit15=1，否则保持 0（AbsEncoder）；
   - EnDat3 watchdog 和请求码在 FPGA 内硬编码，MCU 不可配。
4. 建议分阶段实施：
   - **阶段 1**：补齐 FPGA 反馈映射，MCU 增加 `ENC_PROTOCOL_ENDAT3` 薄适配，支持单圈 23bit。
   - **阶段 2**：多圈、参数读写、运行时协议切换。

---

## 2. 现有 MCU 编码器架构

### 2.1 分层

```text
Fieldbus / API
  EncoderType
  EncoderProtocolSelection
  EncoderResolution
  AbsoluteSystemSelection
        │
        ▼
MTRS（电机参数、编码器类型/协议选择、分辨率）
        │
        ▼
ENC（公共编码器框架）
  ├── ENC.c            状态分发、位置/多圈读取
  ├── ENC_Feedback.c   位置/速度反馈处理（与协议无关）
  ├── ENC_Fault.c      故障判断
  ├── ENC_IF.c         与 fieldbus 的接口适配
  ├── ENC_SmartAbs.c   SmartAbs 协议适配
  └── ENC_ServoSense.c ServoSense 协议适配
        │
        ▼
FPGA 寄存器接口（FPGA.h / FPGA_Desc.h / FPGA_Update.c）
        │
        ▼
FPGA EnDat3 master（已实现）
```

### 2.2 关键文件

| 文件 | 作用 |
|---|---|
| `MotorControl/Configuration/CFG_Generic.h` | `E_EncType`、`E_EncProtocol`、类型/协议映射 |
| `MotorControl/Configuration/CFG_MotorRating.h` | `CFG_GetEncResolution()`、电角度 offset |
| `MotorControl/ControlComponents/Function/ENC.c` | `ENC_vInit`、`ENC_vMainFunction`、协议分发 |
| `.../ENC_SmartAbs.c` | SmartAbs 协议状态机（EEPROM/多圈/ID） |
| `.../ENC_ServoSense.c` | ServoSense 协议状态机 |
| `.../ENC_Feedback.c` | 位置/速度反馈处理（Linear/Rotary/Inc） |
| `.../ENC_Fault.c` | 编码器故障判断 |
| `.../ENC_IF.c` | 编码器故障/位置有效性接口 |
| `.../MTRS_Instance.c` | `EncoderType` / `EncoderProtocolSelection` 参数读写 |
| `MotorControl/FPGA/FPGA.h` | `T_FpgaFbk` 反馈数据结构 |
| `MotorControl/FPGA/FPGA_Desc.h` | FPGA 寄存器地址和寄存器结构 |
| `MotorControl/FPGA/FPGA_Init.c` | `SpeedScl`、`ElecAngCoef`、编码器配置 |
| `MotorControl/FPGA/FPGA_Update.c` | 周期读取 FPGA 反馈、写控制命令 |
| `Common/fpga.config.c` | 按编码器协议选择 FPGA 镜像 |

### 2.3 现有数据流

```text
FPGA_FBK->PosMotorEnc / EncSinglePos
        │  (23bit 单圈位置)
        ▼
FPGA_n32GetEncPos()
        │
        ▼
ENC_vMainFunction()
  u32SingleTurnPos = FPGA_n32GetEncPos()
        │
        ▼
ENC_vFeedbackHandler()
  ENC_FBK_vAbsRotaryModeHandler() / Linear / Inc
        │
        ▼
用户单位位置、位置增量、速度
```

速度链路：

```text
FPGA_FBK->SpdFdb (0.0001rpm)
        │
        ▼
FPGA_n32GetSpdDirFbk()
        │
        ▼
ENC_vMainFunction() 100ms 窗口平均
        │
        ▼
n16ActualSpeed
```

---

## 3. FPGA 寄存器接口现状

### 3.1 MCU 使用的反馈寄存器

| 寄存器 | 地址 | 当前内容 | EnDat3 可用性 |
|---|---:|---|---|
| `EncState` | 0x102 | `{15'd0, AbsCommErr}` | 只有 CRC 后的通信错误，PHY/WD/Strobe 不可见 |
| `EncErr` | 0x103 | AbsEncoder ALMC/SF 映射 | 位语义按 SmartAbs 定义，不完全适配 EnDat3 |
| `PosMotorEnc` | 0x106/0x107 | `AbsAngle`（23bit） | ✅ 可用 |
| `EncSinglePos` | 0x129/0x12A | `AbsAngle`（23bit） | ✅ 可用 |
| `EncMultiPos` | 0x12B | `Multiturn`（`hpf_mt`） | ✅ 单圈时为 0 |
| `EncRespStatus` | 0x125 | `{8'd0, endat3_lph_status}` | 不是 `DataValid`，不能当帧有效标志 |
| `EncRespAddr` | 0x126 | `{8'd0, endat3_lpf_fid}` | 仅参数/总线响应时有意义 |
| `EncRespData` | 0x127/0x128 | `endat3_lpf_bgrsp` | 当前请求码下通常为 0 |
| `EncProtocol` | 0x135 | **未连接（读 0）** | ❌ 需要 FPGA 补齐 |
| `EncId` | 0x13F | `{8'h00, 8'd0}` | ❌ EnDat3 恒 0，不能识别类型 |
| `DeltaPos` | 0x131/0x132 | FPGA 位置增量 | ✅ 可用 |
| `MecAng` | 0x110 | 16bit 机械角 | ✅ 可用 |

### 3.2 关键缺口

1. **`EncProtocol` 未连接**
   - `PmsmCtrlTop_Mars.v` 的 `.Data53()` 为空，MCU 读到 0。
   - `PROC_FUNC_Protection.c` 只有在 `u16EncProtocol != 0` 时才做协议匹配检查，因此当前检查被跳过。

2. **EnDat3 错误状态没有完整映射到 `EncState`/`EncErr`**
   - `EncoderTop.v` 中：
     - `endat3_err_timeout = 1'b0`
     - `endat3_framing_error = 1'b0`
     - `endat3_data_error = 1'b0`
     - `endat3_crc_err = endat3_hpf_crc_error`
   - `o_status`（bit2 PHY、bit3 watchdog、bit4 strobe）没有接到任何反馈寄存器。
   - `EncErr` 中虽然通过 `AbsEncALMC = endat3_hpf_status` 带入了编码器状态字节，但这些位在 `FaultTop` 里按 SmartAbs 的 ALMC 语义映射，不能直接当 EnDat3 状态使用。
   - 结果：编码器掉线/PHY 错误时，MCU 可能只看到位置不更新，不一定报编码器故障。

3. **`EncId` 恒 0**
   - `assign endat3_enc_id = 8'd0;`
   - 不能像 SmartAbs 那样用 `EncId` 识别编码器类型，EnDat3 适配层必须跳过 ID 识别。

4. **协议选择位 bit15 由 MCU 下发**
   - `WriteReg1.v`：
     ```verilog
     12'h026: EncRequestControl <= Data;  // bit15 = 1: EnDat3, 0: AbsEncoder
     ```
   - MCU 在 `ENC_vMainFunction()` 的 EnDat3 分支中，只有
     `CFG_bIsEncTypeInProtoSel(eEncType, ENC_PROTOCOL_ENDAT3)` 为 TRUE 时
     才把 `T_EncReqCmd.bit.Endat3Sel` 置 1。
   - **不能放在 `ENC_vInit()`**：`FuncCompInit()` 先于 `FpgaCompInit()` 执行，
     `ENC_vInit()` 里写入的 bit15 会被后面的 `FPGA_vInit()` →
     `memset(&pThis->tCtrlCommand, 0, ...)` 清掉，导致 FPGA 一直停在 AbsEncoder，
     表现为无位置/无测速。
   - `ENC_vMainFunction()` 在 `FPGA_vFastUpdateOut()` 之前执行，写出的 bit15
     会在同一快速任务周期内下发到 FPGA。
   - 协议或编码器类型不匹配时 bit15 保持 0，FPGA 继续走 AbsEncoder 路径。

5. **EnDat3 watchdog / 请求码不可配**
   - `EncoderTop.v` 中 `i_cfg_wd_timeout = 16'd4000`、请求码 `0x09` 都是硬编码。
   - MCU 的 `FPGA_CFG->EncTimeOutLim`（0x02A）只影响旧 AbsEncoder 超时，不影响 EnDat3 watchdog。

6. **`AbsoluteSystemSelection` 默认是 Incremental**
   - APITable 默认值为 2（Incremental）。
   - EnDat3 单圈绝对编码器必须用 1（Rotary），否则 `ENC_Feedback` 会走增量模式，位置链路错误。

7. **部分协议分支缺少默认返回**
   - `PROC_bEncoderMultiturnErrClearEnable()`、`ENC_eClearMultiTurn()`、`ENC_eConfigMultiTurn()`、`ENC_eAckBattery()` 对未知协议没有返回值/分支。
   - 增加 EnDat3 时必须补齐，避免未定义行为。

---

## 4. 设计目标

### 4.1 阶段 1（建议先做）

- 支持 EnDat3 单圈 23bit 绝对编码器。
- 位置、速度、机械角、电角度复用现有链路。
- 能正确报出：
  - 编码器未连接 / 通信超时；
  - PHY 错误；
  - CRC 错误；
  - Strobe 错误；
  - 编码器报警状态（至少透传原始状态）。
- 参数/API 能选择 EnDat3。
- 不改动现有 SmartAbs/ServoSense 行为。

### 4.2 阶段 2（后续）

- EnDat3 多圈。
- EnDat3 参数读写（通过 FPGA request/response）。
- 运行时协议切换（需要 FPGA 去掉 bit15 强制）。
- 编码器 ID / 厂商信息读取。

---

## 5. MCU 侧设计

### 5.1 枚举与类型扩展

`CFG_Generic.h`：

```c
typedef enum E_EncType
{
    ENC_TYPE_SVSENSE_STABS_20BIT = 0,
    ENC_TYPE_SVSENSE_ELEC_MTABS_20_16BIT,
    ENC_TYPE_SMART_STABS_17BIT,
    ENC_TYPE_SMART_ELEC_MTABS_17_16BIT,
    ENC_TYPE_SMART_STABS_23BIT,
    ENC_TYPE_SMART_ELEC_MTABS_23_16BIT,
    ENC_TYPE_SMART_MECH_MTABS_23_12BIT,
    ENC_TYPE_ENDAT3_STABS_23BIT,          // 新增：单圈 23bit
    // ENC_TYPE_ENDAT3_ELEC_MTABS_23_16BIT, // 阶段 2：多圈 23/16bit
    ENC_TYPE_MAX_NUM
} E_EncType;

typedef enum E_EncProtocol
{
    ENC_PROTOCOL_SVSENSE,    // 0
    ENC_PROTOCOL_SMART_ABS,  // 1
    ENC_PROTOCOL_ENDAT3,     // 2，与 FPGA EncProtocol 寄存器一致
    ENC_PROTOCOL_MAX_NUM
} E_EncProtocol;
```

映射表：

```c
static const T_EncTypeSelMap g_atEncTypeSelMap[] = {
    ...
    {ENC_PROTOCOL_ENDAT3, ENC_TYPE_ENDAT3_STABS_23BIT},
};
```

辅助函数：

```c
CFG_eGetDefaultEncTypeByProtoSel():
    case ENC_PROTOCOL_ENDAT3: return ENC_TYPE_ENDAT3_STABS_23BIT;

CFG_GetEncResolution():
    case ENC_TYPE_ENDAT3_STABS_23BIT: return (1u << 23);

CFG_bIsEncTypeMultiTurn():
    case ENC_TYPE_ENDAT3_STABS_23BIT: return FALSE;  // 阶段 1
```

`CFG_GetElecAngleOffset()` 增加 EnDat3 分支。首版如果没有标定值，可暂用 `ELEC_ANGLE_OFFSET_SMARTABS_SVSENSE`，但正式版本应按电机/编码器组合标定。

### 5.2 新增 `ENC_Endat3.c/h`（纯协议状态机）

`ENC_Endat3.c/h` 只包含协议状态机，不包含 `ENC.h` / `FPGA.h`，也不直接访问 `T_ENC`。接口改为纯数据输入/输出，不再使用回调函数：

- `T_EncEndat3Input`：`u16State`、`u16Error`、`bErrorClearReq`；
- `T_EncEndat3Output`：`bFeedbackEnable`；
- `ENC_Endat3_Init()` / `ENC_Endat3_Process()` / `ENC_Endat3_Reset()`；
- 只依赖 `STD_Types.h`。

`ENC.c` 只做数据搬运，不再实现 EnDat3 回调函数：

- 读 `FPGA_tGetEncState()` / `FPGA_tGetEncErr()`，填入 `T_EncEndat3Input`；
- 调用 `ENC_Endat3_Process()`；
- 把 `T_EncEndat3Output.bFeedbackEnable` 写回 `bFlagInitFeedbackEnable`；
- 清多圈/配置多圈/AckBattery/ResetFault 直接返回或调用 `ENC_Endat3_Reset()`。

状态字 bit 定义在 `ENC_Endat3.h`，由模块自己解码：

```c
#define ENC_ENDAT3_STATE_RX_COMM_ERR   (1u << 0)  // EncState bit0
#define ENC_ENDAT3_ERR_TIMEOUT         (1u << 1)  // EncErr bit1
#define ENC_ENDAT3_ERR_CRC             (1u << 2)  // EncErr bit2
```

`ENC_Endat3.h`：

```c
typedef struct T_EncEndat3Input
{
    uint16  u16State;
    uint16  u16Error;
    boolean bErrorClearReq;
} T_EncEndat3Input;

typedef struct T_EncEndat3Output
{
    boolean bFeedbackEnable;
} T_EncEndat3Output;

typedef struct T_EncEndat3
{
    E_EncEndat3State    eState;
    uint16              u16InitDelay;
    T_EncEndat3Status   tStatus;
    T_EncEndat3Input    tInput;   // 上层写入
    T_EncEndat3Output   tOutput;  // 上层读取
} T_EncEndat3;

void ENC_Endat3_Init(T_EncEndat3* pThis);
SECTION(".itcm.EncFunc") void ENC_Endat3_Process(T_EncEndat3* pThis);
void ENC_Endat3_Reset(T_EncEndat3* pThis);
```

`T_ENC` 增加：

```c
T_EncEndat3 tEndat3Protocol;
```

`ENC.c` 只保留数据搬运：

```c
T_EncState tState = FPGA_tGetEncState(pThis->tInit.ptFpgaInstance);
T_EncError tError = FPGA_tGetEncErr(pThis->tInit.ptFpgaInstance);

pThis->tEndat3Protocol.tInput.u16State       = tState.all;
pThis->tEndat3Protocol.tInput.u16Error       = tError.all;
pThis->tEndat3Protocol.tInput.bErrorClearReq = (pThis->tInit.pfbErrClrEnable != NULL) ?
                                               pThis->tInit.pfbErrClrEnable() : FALSE;

ENC_Endat3_Process(&pThis->tEndat3Protocol);
pThis->bFlagInitFeedbackEnable =
    (pThis->tEndat3Protocol.tOutput.bFeedbackEnable == TRUE) ? 1 : 0;
```

### 5.3 状态机

```c
void ENC_Endat3_Process(T_EncEndat3* pThis)
{
    pThis->tOutput.bFeedbackEnable = FALSE;

    switch (pThis->eState)
    {
        case E_ENC_ENDAT3_STATE_INIT:
            if (pThis->u16InitDelay < C_ENC_ENDAT3_INIT_DELAY)
            {
                pThis->u16InitDelay++;
            }
            else
            {
                pThis->u16InitDelay = 0;
                pThis->eState       = E_ENC_ENDAT3_STATE_OP;
                pThis->tOutput.bFeedbackEnable = TRUE;
            }
            break;

        case E_ENC_ENDAT3_STATE_OP:
            ENC_Endat3_vDecodeStatus(pThis);
            if (ENC_Endat3_bStatusIsFault(&pThis->tStatus))
            {
                pThis->eState = E_ENC_ENDAT3_STATE_FAULT;
            }
            else
            {
                pThis->tOutput.bFeedbackEnable = TRUE;
            }
            break;

        case E_ENC_ENDAT3_STATE_FAULT:
            if (pThis->tInput.bErrorClearReq == TRUE)
            {
                ENC_Endat3_Reset(pThis);
            }
            break;

        default:
            ENC_Endat3_Reset(pThis);
            break;
    }
}
```

首版不建议在状态机里做 EEPROM/ID 读取，因为：
- `EncId` 恒 0；
- 当前请求码固定 `0x09`，没有参数读写通道；
- 位置和速度不依赖这些信息。

### 5.4 故障映射

MCU 侧建议使用现有故障码：

| EnDat3 事件 | FPGA 位 | MCU 故障 |
|---|---|---|
| watchdog 超时 | `EncErr.TimeOutErr` | `FAULT_ENC_NC` |
| HPF/LPH/LPF CRC | `EncErr.CrcErr` | `FAULT_ENC_DIST_ERR` |
| PHY 错误 | `EncErr.FrmStopErr`（bit0 ← `AbsEncSF[0]`） | `FAULT_ENC_COMM_ERR` |
| Strobe 错误 | `EncErr.FrmStartErr`（bit3 ← `FrameOnFault`） | `FAULT_ENC_COMM_ERR` |
| 编码器报警 | `EncErr.FullAbsStatus` / 原始状态 | `FAULT_ABSENC_*`（按手册映射） |
| 协议不匹配 | `bEncProtocolMatchErr` | `FAULT_ENC_MATCH_ERR` |

`ENC_Fault.c` 增加：

```c
else if (pThis->tInit.eEncProtocol == ENC_PROTOCOL_ENDAT3)
{
    if (tFpgaEncError.bit.TimeOutErr)
    {
        FAULT_vReport(..., FAULT_ENC_NC);
    }
    else if (tFpgaEncError.bit.CrcErr)
    {
        FAULT_vReport(..., FAULT_ENC_DIST_ERR);
    }
    else if (tFpgaEncError.bit.FrmStartErr || tFpgaEncError.bit.FrmStopErr)
    {
        FAULT_vReport(..., FAULT_ENC_COMM_ERR);
    }
    // 编码器报警位按 EnDat3 状态字节映射
}
```

如果暂时不想改 `EncErr` 位定义，也可以在 MCU 侧直接读新增的 `Endat3Status` 寄存器，用原始 `o_status` 判断。

> **更新：** FPGA 已把 EnDat3 `o_status` 映射到 `EncErr`：PHY 错误 → `FrmStopErr`（`AbsEncSF[0]`），Strobe 错误 → `FrmStartErr`（`FrameOnFault`）。两路都在 `i_clk` 域锁存、保持到 FaultClear，不经响应 FIFO。MCU 侧可在 `ENC_Fault.c` 的 `FrmStopErr/FrmStartErr` 分支中上报 `FAULT_ENC_COMM_ERR`（当前该分支仍为空操作，需同步启用）。

### 5.5 初始化与参数

推荐配置：

| 参数 | 值 | 说明 |
|---|---|---|
| `EncoderProtocolSelection` | 2 | EnDat3 |
| `EncoderType` | 7 | EnDat3 单圈 23bit |
| `EncoderResolution` | 8,388,608 | `2^23` |
| `AbsoluteSystemSelection` | 1 | Rotary（单圈绝对） |
| `ElectricAngleOffset` | 按电机标定 | 与 SmartAbs 类似 |
| `EncoderCRCErrorLimit` | 按现场需求 | 默认即可 |
| `EncoderTimeoutLimit` | 按现场需求 | 仅旧 AbsEncoder 使用；EnDat3 watchdog 需 FPGA 支持 |

`ENC_vInit()` 增加：

```c
memcpy(&pThis->tInit, ptInit, sizeof(pThis->tInit));

/* 公共分辨率赋值提前到 switch 之前，协议可以在 case 内覆盖 */
pThis->u32EncResolution = ptInit->u32EncResolution;
pThis->u32HalfEncRes    = ptInit->u32EncResolution / 2;

switch (pThis->tInit.eEncProtocol)
{
    case ENC_PROTOCOL_SVSENSE:
        ENC_vSvsInit(pThis);
        break;

    case ENC_PROTOCOL_ENDAT3:
        ENC_Endat3_Init(&pThis->tEndat3Protocol);
        pThis->bFlagInitFeedbackEnable = 0;
        pThis->u32EncResolution        = ((uint32)1 << 23);
        pThis->u32HalfEncRes           = pThis->u32EncResolution / 2;
        pThis->tPara.eEncAbsMode       = ENC_ABS_MODE_ROTARY;
        pThis->bFlagReadEncE2RomDone   = TRUE;
        break;

    case ENC_PROTOCOL_SMART_ABS:
    default:
        ENC_vSmartAbsInit(pThis);
        break;
}
```

这样 EnDat3 的初始化和其他协议一样都在 `switch` 的 `case` 内，
公共分辨率只赋值一次，EnDat3 在自身 `case` 中覆盖为 2^23。
`ENC_vFaultInit()` / `ENC_vFeedbackInit()` / `ENC_IF_vInit()` 不依赖
`u32EncResolution`，因此把公共赋值提前不会影响它们的行为。

`ENC_vMainFunction()` 同理，EnDat3 分支调用纯状态机 `ENC_Endat3_Process()`。

`PROC_Init.c` 中建议：

```c
if (tEncInit.eEncProtocol == ENC_PROTOCOL_ENDAT3)
{
    // 单圈绝对编码器默认 Rotary
    if (g_ptEnc->tPara.eEncAbsMode == ENC_ABS_MODE_INC)
    {
        int32 n32Mode = ENC_ABS_MODE_ROTARY;
        (void)ENC_eSetPara(g_ptEnc, ENC_PARA_ABS_MODE, &n32Mode);
    }
}
```

### 5.6 API / 参数表

`APITableMars/APIDefinitions_E550_EP_400.xml`（以及 200V 版本）：

1. `EncoderProtocolSelection`
   ```xml
   <Description>0: Rsvd
   1: SmartAbs
   2: EnDat3</Description>
   <Units>0: Rsvd; 1: SmartAbs; 2: EnDat3</Units>
   <Min>0</Min>
   <Max>2</Max>
   ```

2. `EncoderType`
   ```xml
   <Description>...
   7: EnDat3_SingleTurn_23bit</Description>
   <Units>...; 7: EnDat3_SingleTurn_23bit</Units>
   <Min>0</Min>
   <Max>7</Max>
   ```

3. 重新生成：
   - `APIDefinitions.c/h`
   - `api.object.c`
   - `icm.h`
   - `excelGen.c/h`
   - `MTRS_Instance.c` 中的读写映射

4. `MTRS_Instance.c` 增加一致性检查：
   - `EncoderProtocolSelection == 2` 时，`EncoderType` 必须是 7（阶段 1）；
   - 不匹配时返回 `PAR_ERR_VALUE` 或自动切换到默认类型。

### 5.7 FPGA 侧需要补齐的接口

MCU 侧设计依赖以下 FPGA 修改：

1. **`EncProtocol` 反馈**
   ```verilog
   .Data53(use_endat3 ? 16'd2 : 16'd1)
   ```
   或增加 MCU 可写的协议寄存器，再回读。

2. **EnDat3 错误映射**
   ```verilog
   assign endat3_err_timeout    = endat3_status[3];       // watchdog
   assign endat3_framing_error  = endat3_status[2] |      // PHY
                                  endat3_status[4];       // strobe
   assign endat3_data_error     = endat3_status[2] |
                                  endat3_status[4];
   assign endat3_crc_err        = endat3_hpf_crc_error |
                                  endat3_lph_crc_error |
                                  endat3_lpf_crc_error;
   ```

3. **原始状态寄存器**
   - 使用空闲反馈寄存器（例如 `Data68` / 0x144）：
     ```verilog
     .Data68({8'h00, endat3_status})
     ```
   - MCU 侧在 `T_FpgaFbkRegGrp` 增加对应字段，并在 `FPGA_Update.c` 读取。

4. **帧有效/帧计数（推荐）**
   - 暴露 `endat3_rsp_frame_wr` 或一个 16bit 帧计数器，便于 MCU 判断数据是否更新。

5. **watchdog 可配（阶段 2）**
   - 把 `i_cfg_wd_timeout` 接到 `EncTimeOutLim` 或新寄存器；
   - 注意换算：`t_wd = N / f_clk_sys`，当前 100MHz 下 4000 = 40µs。

6. **请求码可配（阶段 2）**
   - 把 `endat3_req` 改为由 `EncReqAddr/Data` 或新寄存器驱动；
   - 用于 EnDat3 参数读写、故障清除。

7. **运行时切换（可选）**
   - `WriteReg1.v` 改为 `EncRequestControl <= Data;`
   - MCU `T_EncReqCmd` 增加 bit15 `Endat3Sel`；
   - 切换只在伺服 OFF 时允许。

---

## 6. 代码修改清单

| 文件 | 修改 |
|---|---|
| `CFG_Generic.h` | 增加 `ENC_PROTOCOL_ENDAT3`、`ENC_TYPE_ENDAT3_STABS_23BIT`、映射表、辅助函数 |
| `CFG_MotorRating.h` | `CFG_GetEncResolution()` / `CFG_GetElecAngleOffset()` 增加 EnDat3 |
| `ENC.h` | `T_ENC` 增加 `T_EncEndat3` |
| `ENC.c` | 初始化/主循环/清多圈/配置多圈/AckBattery/ResetFault 增加 EnDat3 分支 |
| `ENC_Endat3.c/h` | 新增薄适配模块 |
| `ENC_Fault.c` | 增加 EnDat3 故障分支 |
| `ENC_IF.c` | 替换 Endat 预留注释为实际 EnDat3 分支 |
| `PROC_Init.c` | EnDat3 默认 `Rotary`、参数传递 |
| `PROC_Interaction.c` | `PROC_bEncoderMultiturnErrClearEnable()` 增加 EnDat3 返回 |
| `MTRS_Instance.c` | 参数一致性检查 |
| `FPGA_Init.c` | `EncProtocol` 读取/回退、EnDat3 配置 |
| `FPGA_Update.c` | 读取 EnDat3 原始状态/帧计数（如新增寄存器） |
| `FPGA_Desc.h` | 新增 `Endat3Status` / `EncFrameCnt` 字段 |
| `fpga.config.c` | `ENC_PROTOCOL_ENDAT3` 的 FPGA 镜像选择 |
| `APITableMars/APIDefinitions_E550_EP_*.xml` | 协议/类型范围与描述 |
| 生成的 `APIDefinitions.c/h`、`api.object.c`、`icm.h`、`excelGen.c/h` | 重新生成 |

> CMake 使用 `file(GLOB_RECURSE sources *.c *.h)`，新增 `.c` 文件后重新运行 CMake 即可，不需要手工加源文件列表。

---

## 7. 实施步骤

### 阶段 1：单圈 23bit 打通

1. FPGA 补齐 `EncProtocol = 2`、EnDat3 错误映射、原始状态寄存器。
2. MCU 增加枚举/类型/分辨率/映射表。
3. 新增 `ENC_Endat3.c/h`，接入 `ENC` 分发。
4. `ENC_Fault.c` / `ENC_IF.c` 增加 EnDat3 分支。
5. APITable 增加 `EncoderProtocolSelection=2`、`EncoderType=7`。
6. `fpga.config.c` 选择 EnDat3 镜像。
7. 上机验证位置/速度/故障。

### 阶段 2：多圈与参数

1. 增加 `ENC_TYPE_ENDAT3_ELEC_MTABS_23_16BIT`。
2. 使用 `EncMultiPos` 作为多圈值。
3. FPGA 支持 EnDat3 参数请求/响应。
4. MCU 实现多圈清零、故障清除、编码器参数读取。

### 阶段 3：协议选择位改由 MCU 下发

1. FPGA 去掉 `Data | 16'h8000`（已完成）。
2. MCU `T_EncReqCmd` 增加 `Endat3Sel`（bit15）。
3. `ENC_vMainFunction()` 的 EnDat3 分支在协议和编码器类型都匹配时置 bit15=1，否则保持 0。
   - 放在 `ENC_vMainFunction()` 而不是 `ENC_vInit()`，是因为 `ENC_vInit()` 早于
     `FPGA_vInit()`，初始化阶段的 bit15 会被 `FPGA_vInit()` 的 `memset` 清掉。
4. 若后续需要运行中切换，再增加协议切换状态机，并限制在伺服 OFF、编码器无故障时执行。

---

## 8. 验证计划

### 8.1 静态检查

- `EncoderProtocolSelection=2`、`EncoderType=7` 时编译通过；
- `CFG_bIsEncTypeInProtoSel()` 返回 TRUE；
- `ENC_vInit()` / `ENC_vMainFunction()` 进入 EnDat3 分支；
- 原有 SmartAbs/ServoSense 配置不受影响。

### 8.2 台架验证

| 项目 | 预期 |
|---|---|
| `EncProtocol` 回读 | 2 |
| `EncState` / `EncErr` | 正常时 0 |
| `MecAng` | 一整圈 0~65535 |
| `ElecAng` | 每圈循环 P 次（P=极对数） |
| 100rpm | `SpeedActual ≈ 1,000,000`（0.0001rpm） |
| 位置方向 | 与电机方向一致，`MotorDir` 可翻转 |
| 拔掉编码器 | 报 `FAULT_ENC_NC` 或 `FAULT_ENC_COMM_ERR` |
| 注入 CRC 错误 | 报 `FAULT_ENC_DIST_ERR` |
| 故障恢复 | 清故障后位置/速度恢复 |
| 断电重启 | 参数保持，编码器重新初始化正常 |

### 8.3 与 FPGA SignalTap 对照

- MCU 读到的 `EncState`/`EncErr` 与 FPGA `o_status` 一致；
- MCU 位置与 FPGA `o_hpf_st`（23bit，parser 直接截断 HPF 字 `[31:9]`）一致；
- MCU 速度与 FPGA `SpdFdb` 一致。

---

## 9. 风险与注意事项

1. **`AbsoluteSystemSelection` 默认是 Incremental**
   - 必须为 EnDat3 单圈设置为 Rotary（1），否则位置链路错误。
   - 建议在 `ENC_vInit()` 中按协议自动纠正，而不是只依赖用户参数。

2. **`EncId` 不能用于 EnDat3 类型识别**
   - FPGA 当前恒 0；EnDat3 适配层不要走 SmartAbs 的 ID 识别流程。

3. **协议匹配检查**
   - 只有 FPGA `EncProtocol != 0` 时 MCU 才检查；补齐后要确保 `EncoderType=7` 与协议 2 匹配，否则会报 `FAULT_ENC_MATCH_ERR`。

4. **23bit vs 32bit**
   - 当前 FPGA 输出 23bit，`u32EncRes=2^23`，`SpeedScl=1,966,080`。
   - 如果以后切到 32bit，必须同步改 `CFG_GetEncResolution()`、`SpeedScl`、位置回读和 PTO/PSO 比较单位。

5. **Watchdog 换算**
   - EnDat3 watchdog 当前硬编码 4000 @100MHz = 40µs。
   - 如果 `clk_sys` 改成 50MHz，必须改成 2000，否则 80µs 超过 62.5µs 帧周期。

6. **FPGA 镜像选择**
   - `fpga.config.c` 目前只处理 SVSENSE / SMART_ABS 两种协议。
   - 增加 EnDat3 后必须确保加载的是支持 EnDat3 的镜像，否则 MCU 配置与 FPGA 不匹配。

7. **单圈/多圈语义**
   - 阶段 1 只支持单圈；`EncMultiPos` 可能为 0，`CFG_bIsEncTypeMultiTurn()` 必须返回 FALSE。
   - 多圈版本需要明确 `hpf_mt` 的符号/范围。

8. **故障清除**
   - 当前 FPGA 没有 EnDat3 故障清除请求通道；首版清故障可能只能通过重新初始化或断电。
   - 如果现场需要在线清故障，阶段 2 必须补 FPGA 请求接口。

---

## 10. 建议的最小落地范围

如果目标是“先让 EnDat3 在 E550 上跑起来”，建议只做：

1. FPGA：`EncProtocol=2` + EnDat3 `o_status` 映射到 `EncState/EncErr`。
2. MCU：`ENC_PROTOCOL_ENDAT3` + `ENC_TYPE_ENDAT3_STABS_23BIT` + `ENC_Endat3.c` 最小状态机。
3. APITable：协议 2、类型 7。
4. 参数：`EncoderResolution=2^23`、`AbsoluteSystemSelection=Rotary`。

这样不改动位置/速度算法，也不依赖 EEPROM/参数读写，风险最低。
