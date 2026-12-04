# EnDat3 后台数据读写开发计划

> 文档状态：可执行开发计划（Design / Plan）
> 适用分支：FPGA `dev_Endat3`；MCU `dev_endat3Spd`
> 当前阶段：EnDat3 phase‑1 位置/速度已打通，准备实现后台通道（BGREQ/BGRSP）读写
> 编写日期：2026-11-27

---

## 1. 目标与范围

### 1.1 目标

在现有 EnDat3 phase‑1（单圈 23bit 位置 + 速度）基础上，实现：

1. 通过 EnDat3 **后台通道**读写编码器存储器/参数；
2. 支持 `NOP (0x01)`、`READ (0x02)`、`WRITE (0x03)`；
3. 后续可扩展 `AUTH (0x80)`、`PROTECT (0x81)`、`RECONFIGURE (0x04)`；
4. 后台读写不影响前台位置/速度采集，不阻塞控制环；
5. 先打通 FPGA/IP 后台通路，再实现 MCU 最小驱动，最后接 APITable。

### 1.2 不在本阶段范围

- 不切换到 `e3_master_memif` 架构；
- 不集成 `registerblock.vhd`；
- 不实现总线模式（`G_NUM_BUS_NODES_SUPP > 0`）；
- 不实现安全帧（safety packet）；
- 不改变 phase‑1 的 23bit 位置单位、`ENCRES=23`、`SpeedScl=1966080`；
- 不重写官方后台协议收发逻辑。

### 1.3 关键决策（已确认）

| 编号 | 决策 | 说明 |
|---|---|---|
| D1 | `clk_sys` 保持 **100MHz** | EnDat3 IP 仍为 `clk_rxtx=200MHz` / `clk_sys=100MHz`；后台邮箱做 120MHz ↔ 100MHz CDC |
| D2 | 降低 MCU 接口设计优先级 | 先 FPGA 验证 NOP/READ，再做 MCU 邮箱，最后 APITable |
| D3 | 不手写后台协议收发 | 使用官方 `e3_bg_handler`；不重复实现 BGD 拆分/LPH 状态/BGRSP 等待 |
| D4 | 不集成 `registerblock.vhd` | 当前用 Basic Master；`registerblock` 属于 memif 架构，改动过大 |
| D5 | 借鉴 `e3_master_memif/bg_handler.vhd` | 只借鉴其 `bg_start/bg_abort/BGRSP` 时序逻辑，移植到自研 `EnDat3BgIf.v` |
| D6 | 前台请求改为 `DATA0 (0x00)` | 只有 DATA/DATAz 携带 BGD；send list 0 固定为 BGRSP |
| D7 | 后台一次只允许一个请求 | 由 MCU 侧串行化，避免 BG 通道冲突 |
| D8 | 后台任务低频调用 | 建议 1kHz 或 8kHz 分频，不在 16kHz 电流环内阻塞等待 |

---

## 2. 官方 IP 能力与工程缺口

### 2.1 官方 IP 已提供

`e3_master` 在 `G_IMPL_REQ_HANDLER=1` 时实例化 `e3_bg_handler` / `e3_bus_handler`，提供：

| 信号 | 方向 | 用途 |
|---|---|---|
| `bg_req[47:0]` | IN | 48-bit 后台请求 |
| `bg_addr[7:0]` | IN | 总线地址（点对点填 0） |
| `bg_wait_rsp` | IN | 1：等待 BGRSP；0：离开 BUSY 即完成 |
| `bg_start` | IN | 启动后台请求 |
| `bg_abort` | IN | 中止（BUSY 前有效） |
| `bg_if_state[1:0]` | OUT | 00=IDLE，01=REQ，10=RSP，11=ERR |
| `bg_err_exec` | OUT | LPH.STATUS.BG.ERR_EXEC |
| `bg_rsp_update` | OUT | BGRSP LPF 更新脉冲 |

官方 `e3_bg_handler` 已完成：

- 48-bit BGREQ 拆分为 3 个 16-bit BGD；
- 在 `req[7:0] <= 0x08` 的前台请求中注入 BGD；
- 跟踪 LPH.BG.STATUS（IDLE/RXSTART/RXLAST/BUSY）；
- `bg_wait_rsp=1` 时等待 BGRSP 并产生 `bg_rsp_update`；
- abort、非法状态、`bg_if_state=3` 错误处理。

### 2.2 工程仍需补充

| 缺口 | 处理方式 |
|---|---|
| Basic Master 没有 MCU 寄存器邮箱 | 新增 `EnDat3BgIf.v` |
| `bg_start` 需要保持到 `bg_if_state=1` | `EnDat3BgIf.v` 自动时序 |
| BGRSP 48-bit 需要锁存 | `EnDat3BgIf.v` 在 `bg_rsp_update` / `FID=0x60` 时锁存 |
| 120MHz ↔ 100MHz 多 bit CDC | toggle 握手整体锁存 |
| 前台请求为 0x0C，不带 BGD | 改为 `DATA0 (0x00)` |
| BGRSP 高 16bit 未到 MCU | 新增读寄存器 |
| MCU 无后台组包/状态机 | 扩展 `ENC_Endat3` 或新增 `ENC_Endat3Bg` |
| APITable 未映射后台读写 | 复用/扩展 `EncoderMemory*` 或新增专用 API |

---

## 3. 总体架构

```text
MCU (120MHz 域)                         FPGA
┌─────────────────────┐      ┌──────────────────────────────────────────┐
│ ENC_Endat3 / Bg 状态机│◄────►│ EnDat3BgIf 邮箱/序列器 (clk_sys 100MHz)  │
│  - 组 48-bit BGREQ   │ 寄存器│  - 请求锁存 / start / abort 自动时序     │
│  - 轮询状态/响应      │      │  - BGRSP 捕获 / 状态回读                 │
└─────────────────────┘      │        │                                 │
                             │        ▼                                 │
                             │ e3_master (G_IMPL_REQ_HANDLER=1)         │
                             │  - e3_bg_handler（官方协议层）            │
                             │  - e3_bus_handler（可不用）               │
                             │  - clk_rxtx 200MHz / clk_sys 100MHz       │
                             └──────────────────────────────────────────┘
```

数据流：

```text
MCU 写 BG_REQ0/1/2 + CTRL
        ↓
EnDat3BgIf 锁存请求（120MHz）
        ↓ toggle CDC
EnDat3BgIf 拉高 bg_start（100MHz）
        ↓
e3_bg_handler 在 3 个 DATA0 前台周期中注入 BGD
        ↓
编码器处理，LPH 返回 BG.STATUS，LPF BGRSP 返回 48-bit 响应
        ↓
e3_bg_handler 产生 bg_rsp_update
        ↓
EnDat3BgIf 锁存 BGRSP[47:0] + 状态
        ↓ toggle CDC
MCU 读 STATUS + RSP0/1/2
```

---

## 4. 阶段 0：基线确认与前置检查

### 4.1 任务

| ID | 任务 | 交付物 | 验收 |
|---|---|---|---|
| P0-01 | 确认当前分支/提交 | `git log` 记录 | FPGA `dev_Endat3`、MCU `dev_endat3Spd` |
| P0-02 | 确认 phase‑1 功能仍正常 | 测试记录 | 系统离开 INIT，位置/速度正常 |
| P0-03 | 确认当前 EnDat3 时钟配置 | 配置表 | `clk_rxtx=200MHz`、`clk_sys=100MHz`、`cfg_clkdiv=16`、`cfg_dec=9/18/19/26` |
| P0-04 | 确认前台请求码 | 代码检查 | 当前为 `0x0C`（CLEAR） |
| P0-05 | 确认后台 handler 未使能 | 代码检查 | `G_IMPL_REQ_HANDLER=0`、`i_en_bg_handler=0` |
| P0-06 | 确认 BGRSP 解析现状 | 代码检查 | `e3_rsp_parser_32` 已输出 `o_lpf_bgrsp[47:0]`、`o_lpf_fid`、`o_lpf_valid` |

### 4.2 前置风险

- 当前 `EncoderSwitch` 只打包 BGRSP 低 32bit，后台响应高 16bit 需要新增路径；
- `DATA0` 帧长需实测，避免重新引入 `strobe error`；
- `G_IMPL_REQ_HANDLER=1` 会增加资源/时序压力，需重新 STA。

---

## 5. 阶段 1：FPGA 后台通路（优先）

### 5.1 任务清单

| ID | 任务 | 文件 | 验收 |
|---|---|---|---|
| P1-01 | 使能官方后台 handler | `src/Encoder/EncoderTop.v` | `G_IMPL_REQ_HANDLER(1'b1)` |
| P1-02 | 前台请求改为 DATA0 | `src/Encoder/EncoderTop.v` | `endat3_req = {16'h0000, 8'h00}` |
| P1-03 | 新增 `EnDat3BgIf.v` | `src/Encoder/EnDat3/fpga/basic/EnDat3BgIf.v` | 端口/状态机符合本文第 6 节 |
| P1-04 | 接入 `EnDat3BgIf` | `src/Encoder/EncoderTop.v` | `bg_req/bg_start/bg_abort/bg_if_state/bg_err_exec/bg_rsp_update/lpf_bgrsp` 全部连接 |
| P1-05 | 新增写寄存器 | `src/McuInterface/RWReg/WriteReg1.v` | `0x02B..0x02F` |
| P1-06 | 新增读寄存器 | `src/McuInterface/RWReg/McuInterface.v`、`src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v` | `Data71..Data76` |
| P1-07 | BGRSP FID 过滤 | `EnDat3BgIf.v`（或 parser） | 只在 `FID=0x60` 且 valid 时锁存 |
| P1-08 | 复位/清除 | `EnDat3BgIf.v` | `clear` 能回到 IDLE，清空状态/响应 |
| P1-09 | 超时监控 | `EnDat3BgIf.v` | READ/WRITE 50ms，AUTH/RECONFIGURE 2s |
| P1-10 | 重新综合/STA | Quartus | 资源/时序通过；记录 slack |

### 5.2 使能后台 handler

`EncoderTop.v` 中：

```verilog
e3_master_basic_top #(
    .G_IMPL_REQ_HANDLER (1'b1)
) i_e3_master_basic_top (
    ...
);
```

注意：

- 打开后 `e3_bg_handler` / `e3_bus_handler` 被综合；
- `i_num_bus_slaves=0`、`i_en_bus_req=0`、`i_bus_req=0` 保持点对点模式；
- 仅在 `use_endat3` 时使能后台，避免 AbsEncoder 模式误触发。

### 5.3 前台请求码

```verilog
// EnDat3 后台通信必须通过 DATA/DATAz 传输 BGD。
// DATA0 (0x00) 选择 send list 0，该表固定为 BGRSP。
assign endat3_req = {16'h0000, 8'h00};
```

风险：

- 如果 DATA0 整帧超过 62.5µs，下一次 `start` 会被拒绝；
- 必须先实测整帧时间，再决定是否采用“后台窗口”方案（仅后台请求期间用 DATA0，其余时间回 0x0C）；
- 不推荐使用 `0x09`（DATANOP），它不携带 BGD，且可能沿用带多 LPF 的 send list。

### 5.4 寄存器映射（FPGA）

#### 写寄存器（MCU → FPGA）

| 地址 | 名称 | 位定义 |
|---|---|---|
| `0x02B` | `EnDat3BgReq0` | BGREQ[15:0]（word0） |
| `0x02C` | `EnDat3BgReq1` | BGREQ[31:16]（word1） |
| `0x02D` | `EnDat3BgReq2` | BGREQ[47:32]（word2，高字节 OpCode） |
| `0x02E` | `EnDat3BgCtrl` | bit0 start，bit1 abort，bit2 wait_rsp，bit3 clear |
| `0x02F` | `EnDat3BgAddr` | [7:0] 总线地址（点对点填 0） |

#### 读寄存器（FPGA → MCU）

| 地址 | Data | 名称 | 位定义 |
|---|---|---|---|
| `0x147` | `Data71` | `EnDat3BgStatus` | bit0 busy，bit1 err_exec，bit2 rsp_update，bit3 done，bit4 illegal_state，bit5 timeout，bit7:6 `bg_if_state` |
| `0x148` | `Data72` | `EnDat3BgRsp0` | BGRSP[15:0] |
| `0x149` | `Data73` | `EnDat3BgRsp1` | BGRSP[31:16] |
| `0x14A` | `Data74` | `EnDat3BgRsp2` | BGRSP[47:32] |
| `0x14B` | `Data75` | `EnDat3BgRspInfo` | bit0 valid，bit[7:1] FID |
| `0x14C` | `Data76` | `EnDat3BgErrCode` | BGRSP word0（错误码）或保留 |

说明：

- `Data71..Data79` 当前在 `PmsmCtrlTop_Mars.v` 中空闲，可直接使用；
- 现有 `EncResponseStatus`（LPH 状态）仍可辅助判断 `BG.STATUS` / `BG.ERR_EXEC`；
- 现有 `EncResponseDataL/H` 只有 BGRSP 低 32bit，后台 48bit 响应必须使用新增寄存器。

### 5.5 `EnDat3BgIf.v` 设计

#### 端口

```verilog
module EnDat3BgIf (
    input  wire        clk_reg,        // 120MHz MCU 寄存器域
    input  wire        nres_reg,
    input  wire        clk_sys,        // IP clk_sys 100MHz
    input  wire        nres_sys,
    input  wire        i_use_endat3,

    // MCU 侧请求寄存器
    input  wire [47:0] i_req_data,
    input  wire [7:0]  i_req_addr,
    input  wire        i_req_wait_rsp,
    input  wire        i_req_start_pulse,
    input  wire        i_req_abort_pulse,
    input  wire        i_clear,

    // 到 e3_master
    output wire        o_en_bg_handler,
    output wire [47:0] o_bg_req,
    output wire [7:0]  o_bg_addr,
    output wire        o_bg_wait_rsp,
    output wire        o_bg_start,
    output wire        o_bg_abort,

    // 来自 e3_master / parser
    input  wire [1:0]  i_bg_if_state,
    input  wire        i_bg_err_exec,
    input  wire        i_bg_rsp_update,
    input  wire [47:0] i_lpf_bgrsp,
    input  wire [6:0]  i_lpf_fid,
    input  wire        i_lpf_valid,

    // 回 MCU 的状态/响应
    output wire [15:0] o_status,
    output wire [47:0] o_rsp_data,
    output wire [6:0]  o_rsp_fid,
    output wire        o_rsp_valid
);
```

#### 内部状态机（100MHz 域）

| 状态 | 行为 |
|---|---|
| `BGIF_IDLE` | 等待 `start_pending`；`bg_start=0` |
| `BGIF_START` | 锁存请求，拉高 `bg_start` |
| `BGIF_WAIT_REQ` | 等待 `bg_if_state==1`；到 1 后拉低 `bg_start` |
| `BGIF_RUN` | 等待 `bg_if_state==0` 或 `3`；同时等待 `bg_rsp_update` |
| `BGIF_ABORT` | 拉高 `bg_abort`；等待回到 IDLE/ERR |
| `BGIF_ERROR` | 锁存错误；等待 `clear` 或自动恢复 |

关键时序：

```text
MCU start_pulse
    │
    ▼
bg_start ────────┐
                 │ 保持到 bg_if_state==1
                 ▼
bg_if_state 0 → 1 → 2 → 0
    │
    └─ bg_rsp_update 在 2/0 附近产生，锁存 BGRSP
```

注意：

- `bg_start` 不能由 MCU 轮询释放，必须由 `EnDat3BgIf` 自动在 `bg_if_state==1` 时释放；
- `bg_abort` 只在 BUSY 前有效；BUSY 后按规范用 BGD=0x0000 恢复；
- `bg_rsp_update` 可能只持续一个 `rsp_wr` 周期，必须用边沿/脉冲捕获。

#### CDC

- 请求方向：120MHz 锁存 `{req_data, addr, wait_rsp}`，翻转 `req_toggle`；100MHz 2FF 同步 `req_toggle`，检测边沿后整体锁存。
- 响应方向：100MHz 锁存 `{rsp_data, status, fid}`，翻转 `rsp_toggle`；120MHz 检测边沿后整体锁存。
- 不使用裸 2FF 传 48-bit 多 bit 数据。

### 5.6 阶段 1 验收

| 验收项 | 标准 |
|---|---|
| NOP 回环 | `BGREQ=0x0123456789AB` → `BGRSP=0x0123456789AB` |
| `bg_if_state` | 正常 0→1→2→0 |
| `bg_err_exec` | 0 |
| `bg_rsp_update` | 有脉冲 |
| BGRSP FID | `0x60` |
| 位置/速度 | 无中断、无新增 EncErr |
| 整帧时间 | < 62.5µs |
| 资源/时序 | 编译通过；记录 slack |

---

## 6. 阶段 2：MCU 最小后台驱动

### 6.1 模块划分

| 方案 | 说明 | 建议 |
|---|---|---|
| A. 扩展 `ENC_Endat3.c/h` | 不新增文件，符合“只保留两个文件”约束 | ✅ 默认 |
| B. 新增 `ENC_Endat3Bg.c/h` | 职责清晰，便于测试 | 需确认是否允许新增文件 |

### 6.2 接口定义（方案 A）

```c
typedef enum
{
    E_ENC_ENDAT3_BG_IDLE = 0,
    E_ENC_ENDAT3_BG_SEND,
    E_ENC_ENDAT3_BG_WAIT_REQ,
    E_ENC_ENDAT3_BG_WAIT_DONE,
    E_ENC_ENDAT3_BG_WAIT_RSP,
    E_ENC_ENDAT3_BG_DONE,
    E_ENC_ENDAT3_BG_ERROR,
    E_ENC_ENDAT3_BG_ABORT,
} E_EncEndat3BgState;

typedef struct T_EncEndat3BgIf
{
    void (*pfnWriteReq)(uint16 w0, uint16 w1, uint16 w2, uint16 ctrl, uint16 addr);
    void (*pfnReadStatus)(uint16* pStatus);
    void (*pfnReadRsp)(uint16* w0, uint16* w1, uint16* w2, uint16* info);
} T_EncEndat3BgIf;
```

### 6.3 48-bit BGREQ 组包

#### NOP（0x01）

```c
bg_req = ((uint64)0x01 << 40) |
         ((uint64)data[39:32] << 32) |
         ((uint64)data[31:16] << 16) |
         ((uint64)data[15:0]);
```

#### READ（0x02）

```c
bg_req = ((uint64)0x02 << 40) |
         ((uint64)(addr >> 16) << 32) |
         ((uint64)(addr & 0xFFFF) << 16) |
         ((uint64)0x00 << 8) |
         ((uint64)num_words);
```

字节布局：

```text
byte5=0x02, byte4=addr[23:16], byte3=addr[15:8],
byte2=addr[7:0], byte1=0x00, byte0=num_words
```

#### WRITE（0x03）

```c
bg_req = ((uint64)0x03 << 40) |
         ((uint64)(addr >> 16) << 32) |
         ((uint64)(addr & 0xFFFF) << 16) |
         ((uint64)word);
```

字节布局：

```text
byte5=0x03, byte4=addr[23:16], byte3=addr[15:8],
byte2=addr[7:0], byte1=word[15:8], byte0=word[7:0]
```

### 6.4 任务

| ID | 任务 | 文件 | 验收 |
|---|---|---|---|
| P2-01 | 增加 BG 状态/接口结构 | `ENC_Endat3.h` | 编译/静态检查通过 |
| P2-02 | 实现 BGREQ 组包 | `ENC_Endat3.c` | NOP/READ/WRITE 布局正确 |
| P2-03 | 实现状态机 | `ENC_Endat3.c` | IDLE→SEND→WAIT→DONE/ERROR |
| P2-04 | 超时/重试 | `ENC_Endat3.c` | READ/WRITE 50ms，AUTH/RECONFIGURE 2s |
| P2-05 | 绑定 FPGA 回调 | `ENC.c` | `pfnWriteReq/pfnReadStatus/pfnReadRsp` 正确 |
| P2-06 | 任务调度 | `ENC.c` / T2 任务 | 1kHz 或 8kHz 分频，不阻塞控制环 |
| P2-07 | 错误映射 | `ENC_Endat3.c` | `bg_err_exec` / `bg_if_state=3` / timeout 映射 |
| P2-08 | 对外 API | `ENC_Endat3.h` | `RequestRead/RequestWrite/RequestNop/GetResult/Abort` |

### 6.5 状态机流程

```text
IDLE
  └─ 有请求 → 写 REQ0/1/2、CTRL、ADDR → 置 start
SEND
  └─ 等 FPGA 状态 busy
WAIT_REQ
  └─ 等 bg_if_state==1 → 等 idle/err
WAIT_DONE / WAIT_RSP
  └─ 读 STATUS + RSP0/1/2
  └─ err_exec 或 if_state==3 → ERROR
  └─ 否则 → DONE
ERROR
  └─ 记录错误码；按需 abort/clear；上层决定重试
```

### 6.6 阶段 2 验收

| 验收项 | 标准 |
|---|---|
| NOP | MCU 发起 NOP，收到原样 BGRSP |
| READ | 读取已知区域，结果稳定 |
| 状态机 | 不阻塞、不重入、超时能恢复 |
| 错误 | `bg_err_exec` / `if_state=3` / timeout 正确上报 |
| 并发 | 后台读写期间位置/速度正常 |

---

## 7. 阶段 3：WRITE / AUTH / 权限

### 7.1 任务

| ID | 任务 | 交付物 | 验收 |
|---|---|---|---|
| P3-01 | WRITE 实现 | MCU BGREQ 0x03 | 写入后回读一致 |
| P3-02 | AUTH 0x80 | 48-bit BGREQ 组包 | 正确密码可提升权限 |
| P3-03 | PROTECT 0x81（可选） | 查询/设置权限 | 错误权限被拒绝 |
| P3-04 | 错误码解析 | BGRSP word0 | 映射为可读错误码 |
| P3-05 | 非易失写规则 | 文档/代码 | read‑modify‑write、校验和、掉电保护 |
| P3-06 | 密码管理 | NV 参数/安全存储 | 不硬编码在源码 |

### 7.2 测试顺序

1. NOP 回环；
2. READ 只读区域；
3. AUTH 到 OEM1/OEM2；
4. WRITE 到可写 OEM/测试区；
5. READ 回读；
6. 断电重启验证（仅非易失区）；
7. PROTECT 查询/设置。

### 7.3 推荐测试地址

| 用途 | 地址 | 说明 |
|---|---|---|
| 只读 ID | `0x00001B` | EL.deviceSerial（3 words） |
| 特性列表 | `0x0B0000` | FEATURE（只读） |
| 可写测试 | `0x020030` | SET.freeToUse（需注意 SET 校验和） |
| OEM 区 | `0x050000` / `0x060000` | OEM1/OEM2（需 AUTH） |

> 写 `SET.freeToUse` 前必须确认 SET 结构校验和规则；首轮 WRITE 建议用 OEM 区或专用测试区。

---

## 8. 阶段 4：APITable / 上位机接口（低优先级）

### 8.1 方案

| 方案 | 内容 | 建议 |
|---|---|---|
| 复用 `EncoderMemory*` | 扩展地址高位/状态位/错误码 | ✅ 先做 |
| 新增 `EnDat3Bg*` API 组 | 语义清晰 | 后续可选 |

### 8.2 复用现有 API 的扩展

| 参数 | 扩展 |
|---|---|
| `EncoderMemoryOperationControlword` | bit0 enable，bit1 read，bit2 write，bit3 abort |
| `EncoderMemoryStartAddress` | 16-bit 低地址 |
| `EncoderMemoryStartAddressHigh`（新增） | 8-bit 高地址，组成 24-bit |
| `EncoderMemoryData1..3` | READ 返回 / WRITE 写入 |
| `EncoderMemoryOperationStatusword` | bit0 doing，bit1 done，bit2 error，bit3 err_exec，bit4 illegal_state，bit5 timeout |
| `EncoderMemoryErrorCode`（新增） | BGRSP word0 错误码 |

### 8.3 任务

| ID | 任务 | 文件 | 验收 |
|---|---|---|---|
| P4-01 | 扩展 APITable XML | `APITableMars/APIDefinitions_E550_EP_400.xml`、`_200.xml` | 参数可编译 |
| P4-02 | 生成 API 代码 | `APITableCompiler` | `APIDefinitions.c`、`icm.h` 等更新 |
| P4-03 | 实现 handler | `ENC_Instance.c/h` | 控制字分派到 BG |
| P4-04 | 状态回读 | `ENC_Instance.c` | 上位机可读 done/error |
| P4-05 | 面板/Modbus 映射 | 生成文件 | 地址无冲突 |
| P4-06 | 文档 | Obsidian/接口文档 | 参数说明完整 |

---

## 9. 测试计划

### 9.1 测试用例

| ID | 用例 | 步骤 | 期望 |
|---|---|---|---|
| BG-T01 | NOP 回环 | 发送 `0x0123456789AB` | BGRSP 原样返回 |
| BG-T02 | READ ID | READ `0x00001B`, 3 words | 与编码器 ID 一致 |
| BG-T03 | READ FEATURE | READ `0x0B0000`, 1 word | 与文档一致 |
| BG-T04 | WRITE 测试区 | AUTH → WRITE → READ | 回读一致 |
| BG-T05 | 权限拒绝 | 未 AUTH 写保护区 | `BG_ERR_EXEC=1`，错误码正确 |
| BG-T06 | AUTH 成功 | 正确密码 | 可读写目标区 |
| BG-T07 | abort | 请求中 abort | 回到 IDLE，无挂死 |
| BG-T08 | 超时 | 断开编码器 | timeout 上报，恢复后重试成功 |
| BG-T09 | 并发 | 控制环运行 + 后台读写 | 位置/速度无中断 |
| BG-T10 | 回归 | EnDat3 关闭 | AbsEncoder/ServoSense 正常 |
| BG-T11 | 长跑 | 连续 NOP/READ 1 小时 | 无错误累积、无资源泄漏 |
| BG-T12 | 帧长 | DATA0 整帧 | < 62.5µs，无 strobe error |

### 9.2 验收标准

- NOP BGRSP 与请求一致；
- READ 数据正确且稳定；
- WRITE + 回读一致；
- `bg_err_exec` / `bg_if_state=3` / timeout 均可观测和恢复；
- 后台读写期间位置/速度无中断；
- 整帧 < 62.5µs；
- 资源/时序通过；
- AbsEncoder/ServoSense 回归通过。

---

## 10. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| DATA0 帧长超过 62.5µs | start 被拒绝，strobe error | 实测；必要时仅在后台窗口用 DATA0 |
| `G_IMPL_REQ_HANDLER=1` 增加资源/时序 | 200MHz/120MHz slack 变紧 | 重新 fit + STA；必要时调整 seed |
| 48-bit CDC 不一致 | 请求/响应错位 | toggle 握手整体锁存 |
| `bg_start` 保持过久 | 重复请求 | 硬件自动在 state1 释放 |
| BGRSP 被其他 LPF 覆盖 | 读错数据 | 只锁存 `bg_rsp_update` / `FID=0x60` |
| 权限不足 | READ/WRITE 失败 | 先 AUTH；错误码映射 |
| 非易失写掉电损坏 | 参数/编码器异常 | read‑modify‑write、校验和、避免控制环写 |
| API 扩展破坏 AbsEncoder | 回归风险 | 按协议分派，保留原分支 |
| `clk_sys=100MHz` CDC 复杂 | 邮箱时序 | toggle 握手 + 充分仿真/STA |

---

## 11. 文件级改动清单

### 11.1 FPGA

```text
src/Encoder/EncoderTop.v
  - e3_master_basic_top #(.G_IMPL_REQ_HANDLER(1'b1))
  - endat3_req 改为 DATA0 (0x00)
  - 实例化 EnDat3BgIf
  - 连接 bg_req/bg_addr/bg_start/bg_abort/bg_if_state/bg_err_exec/bg_rsp_update/lpf_bgrsp

src/Encoder/EnDat3/fpga/basic/EnDat3BgIf.v        (新增)
  - 请求邮箱、start/abort 序列、BGRSP 捕获、CDC

src/McuInterface/RWReg/WriteReg1.v
  - 新增 0x02B..0x02F

src/McuInterface/RWReg/McuInterface.v
  - 新增端口并连接 WriteReg1

src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v
  - 新增 Data71..Data76 映射

（可选）src/Encoder/EnDat3/fpga/basic/e3_rsp_parser_32.v
  - 增加 bgrsp_valid / FID 过滤
```

### 11.2 MCU

```text
Application/Common/Source/MotorControl/ControlComponents/Function/ENC_Endat3.c/h
  - BG 子状态机 / BGREQ 组包 / 回调接口
  （若允许新文件，则 ENC_Endat3Bg.c/h）

ENC.c
  - 初始化 BG 接口
  - 慢速任务调用 BG_Process
  - 绑定 FPGA 寄存器读写回调

ENC.h
  - 如采用方案 A，增加 BG 成员

ENC_Instance.c/h
  - 扩展 EncoderMemory* API handler

APITableMars/APIDefinitions_E550_EP_400.xml
APITableMars/APIDefinitions_E550_EP_200.xml
  - 扩展地址高位/状态位/错误码
  - 运行 APITableCompiler
```

### 11.3 文档

```text
C:\szy\03_ObsidianVault\AoVault\工作\Feature\EnDat3\Design\
  - 本文档
  - 更新《MCU端EnDat3接口设计方案》
  - 更新寄存器映射/测试记录
```

---

## 12. 里程碑与排期

| 里程碑 | 内容 | 依赖 | 预计 |
|---|---|---|---|
| M0 | 基线确认 | 无 | 0.5 天 |
| M1 | FPGA 后台通路（NOP） | M0 | 2–3 天 |
| M2 | FPGA 邮箱/寄存器/CDC | M1 | 2–3 天 |
| M3 | MCU NOP/READ | M2 | 3–4 天 |
| M4 | WRITE/回读/abort/超时 | M3 | 3–4 天 |
| M5 | AUTH/PROTECT | M4 | 3–5 天 |
| M6 | APITable/上位机 | M5 | 3–5 天 |
| M7 | 并发/长跑/回归/文档 | M6 | 3–5 天 |
| 合计 |  |  | **约 3–4 周** |

---

## 13. 交付物清单

1. `EnDat3BgIf.v` 源码；
2. `EncoderTop.v` 后台接入；
3. `WriteReg1.v` / `McuInterface.v` / `PmsmCtrlTop_Mars.v` 寄存器映射；
4. `ENC_Endat3.c/h` 后台状态机（或 `ENC_Endat3Bg.c/h`）；
5. `ENC.c` 绑定与任务调度；
6. APITable XML 与生成代码（阶段 4）；
7. 测试记录（NOP/READ/WRITE/AUTH/并发/长跑）；
8. 本开发计划与接口文档更新；
9. 资源/时序报告（Quartus fit/sta summary）。

---

## 14. 回滚方案

| 场景 | 回滚 |
|---|---|
| FPGA 后台通路导致时序不过 | 关闭 `G_IMPL_REQ_HANDLER`，恢复 `0x0C` 请求 |
| DATA0 帧长超限 | 恢复 `0x0C`，改为后台窗口方案 |
| MCU 后台状态机异常 | 禁用 BG 任务，保留 phase‑1 位置/速度 |
| APITable 改动破坏兼容 | 回退 XML/生成文件，保留内部 BG API |
| 现场异常 | 通过参数关闭后台通道，不影响主控制 |

---

## 15. 附录 A：BGREQ/BGRSP 布局

### A.1 48-bit 组成

```text
word0 = BGREQ bytes 0,1
word1 = BGREQ bytes 2,3
word2 = BGREQ bytes 4,5（byte5 = OpCode）
```

### A.2 NOP（0x01）

```text
BGREQ: byte5=0x01, byte4..0 = data[39:0]
48-bit = {0x01, data[39:32], data[31:16], data[15:0]}
```

### A.3 READ（0x02）

```text
byte5=0x02, byte4=addr[23:16], byte3=addr[15:8],
byte2=addr[7:0], byte1=0x00, byte0=num_words
```

### A.4 WRITE（0x03）

```text
byte5=0x03, byte4=addr[23:16], byte3=addr[15:8],
byte2=addr[7:0], byte1=word[15:8], byte0=word[7:0]
```

### A.5 BGRSP

```text
word0 = BGRSP bytes 0,1
word1 = BGRSP bytes 2,3
word2 = BGRSP bytes 4,5
```

- READ：word2/word1/word0 为读回数据；
- WRITE：word0 为写入值，其余为 0；
- 错误：word0 为错误码（具体见 Interface Specification 9.2）。

---

## 16. 附录 B：关键参考

| 资料 | 用途 |
|---|---|
| `3000001_04_a_02_EnDat_3_Interface_Specification_en.pdf` | 6.1 后台原理、6.4 存储器访问、6.5 OpCode、8 存储器映射 |
| `3000004_01_a_02_EnDat_3_Master_Manual_en.pdf` | 5.1.5 后台请求接口、寄存器/信号说明 |
| `e3_bg_handler.vhd` | 官方后台协议状态机 |
| `e3_master_memif/bg_handler.vhd` | `bg_start/bg_abort/BGRSP` 时序参考 |
| `registerblock.vhd` | memif 寄存器文件（本阶段不集成） |
| `e3_rsp_parser_32.v` | BGRSP 48-bit 提取现状 |

---

## 17. 待确认事项

| 编号 | 事项 | 默认方案 |
|---|---|---|
| Q1 | MCU 是否允许新增 `ENC_Endat3Bg.c/h` | 默认不新增，扩展 `ENC_Endat3.c/h` |
| Q2 | API 是否复用 `EncoderMemory*` | 默认复用，扩展地址高位/状态位 |
| Q3 | DATA0 是否常驻 | 默认先常驻并实测帧长 |
| Q4 | 首轮 WRITE 目标区 | 默认 OEM 测试区，避开 SET 校验和 |
| Q5 | AUTH 密码存放 | 默认 NV 参数/安全存储，不硬编码 |

---

*本文档为开发计划，不包含代码修改；所有编译/综合/测试由执行阶段完成。*
