# EnDat 3 后台数据读写开发计划

## 1. 目标与范围

本文档定义当前 `dev_Endat3` 分支上 EnDat 3 后台数据读写的实现计划。范围包括：

- FPGA 后台请求生成、BGRSP 接收、跨时钟域传递。
- MCU 到 FPGA 的 16-bit 请求/响应寄存器映射。
- MCU NOP、READ、WRITE 和写后校验状态机。
- RTL、Quartus、软件和硬件验收。

不在第一阶段实现 `AUTH`、`PROTECT`、`SETPASS` 或 `RECONFIGURE`。

## 实施状态

截至 2026-12-01，已完成：

- BGRSP 独立完成事件与响应数据输出。
- `e3_bg_ctrl` 的 NOP、READ、WRITE 请求组装。
- 官方 `e3_bg_handler` 启用和 DATA0 切换。
- 48-bit 请求/响应 toggle-ack CDC。
- MCU 请求位、响应位和异步 NOP/READ/WRITE API。
- WRITE 后 READ read-back。
- 后台 abort/recovery 和 fault-clear 恢复路径。
- 4 × 48-bit 实时位置 FIFO。
- Quartus 23.1 Analysis & Synthesis 多次执行成功。
- RTL 与 MCU 测试场景已在本计划中定义；具体测试源需在当前分支确认并提交。

仍待完成：

- Questa 仿真运行；环境中 `vlog` 曾可用，但运行时可能缺少 license。
- MCU unit test 执行；需确认测试目录并配置 Ruby/OpenCppCoverage。
- 真实编码器 NOP、READ、WRITE 和 SignalTap 验证。
- 测试编码器地址、权限和非易失性写入恢复方式确认。
- Quartus 项目指定版本 24.1 的 fitter/timing 验证。
- 测试文件在最终分支状态确认前不得视为已通过。

## 2. 设计依据

- HEIDENHAIN 官方源码：`Endat_3/src`。
- HEIDENHAIN 官方文档：`Endat_3/documents`。
- `3000001 EnDat 3 Interface Specification`。
- `3000004 EnDat 3 Master Manual`。
- 当前 FPGA 工程中的 `e3_master`、`e3_bg_handler`、`e3_rsp_parser_32`。
- 当前 MCU 工程中的 `ENC_Endat3`、`FPGA` 和现有编码器参数读写流程。

## 3. 架构决策

最终 FPGA 模块层级为：

```text
EncoderTop
├── AbsEncoder
├── EncoderSwitch
└── EnDat3
    ├── e3_bg_ctrl
    ├── e3_clk_ctrl
    ├── e3_fg_ctrl
    ├── e3_master_core_top
    ├── e3_rsp_parser_32
    └── e3_fg_status_sync
```

`EnDat3` 是 EnDat3 子系统的唯一顶层。`EncoderTop` 不直接访问官方
Master、响应解析器或 clock/reset 内部端口。

### 3.1 复用官方 Background Handler

启用工程中已有的官方 `e3_bg_handler`。不得自行实现 BGREQ 三字传输、BG.STATUS 跟踪和重发状态机。

```text
ABB MCU registers
        |
        v
e3_bg_ctrl adapter
        |
        v
official e3_bg_handler
        |
        v
REQ.DATA / LPH.STATUS / BGRSP LPF
```

### 3.2 不集成官方 registerblock

第一期不集成 `registerblock.vhd`。原因如下：

- 当前工程已有 `WriteReg1.v`、`ReadReg.v` 和 FMC 寄存器体系。
- 官方 `registerblock` 依赖 64-bit memory interface。
- 单独集成它无法工作，还需 `memory_mux`、`bg_handler`、`fg_handler`、
  `response_mem` 和 bus adapter。
- 当前需求不需要完整响应 RAM、安全包、中断管理或官方 13-bit 地址空间。

仅当未来必须兼容官方 Memory Interface、FID RAM、safety collector、IRQ 或
bus mode 时，才整体评估 `e3_master_memif`。

### 3.3 前后台通道分离

- 实时位置继续经过 HPF 和 `encoder_sw` DCFIFO 进入 120 MHz 域。
- 后台请求和 BGRSP 使用独立的一笔事务握手。
- 后台结果不得写入 48-bit 实时位置 FIFO。
- 前台错误由 `e3_fg_status_sync` 同步到 120 MHz。
- 后台事务状态与前台通信错误分开输出，禁止混用位域。

### 3.4 BGRSP 使用独立完成事件

当前 `o_rsp_frame_wr` 在 HPF 完成时有效，不能表示 BGRSP 已更新。

后台响应锁存条件必须同时满足：

```text
rsp_wr
AND lpf
AND final LPF word
AND bg_rsp_update
AND CRC good
AND LPF valid
AND FID == BGRSP
```

## 4. 当前缺口

当前已完成第一阶段 FPGA 和 MCU 接口实现。剩余缺口集中于验证：

1. Questa `vlog` 已通过，但仿真运行仍需要有效 license。
2. MCU unit test 仍需要 Ruby/OpenCppCoverage 环境。
3. 真实编码器的 NOP、READ、WRITE 和 SignalTap 验证尚未执行。
4. 测试编码器的可写地址、权限和断电恢复方式尚未确认。
5. Quartus 24.1 fitter/timing 尚未执行。

## 5. 寄存器接口契约

### 5.1 前台请求

| 状态 | 前台请求 | 用途 |
|---|---:|---|
| 无后台事务 | 保持现有策略 | 实时位置采样 |
| 后台发送、BUSY 或等待响应 | `0x00 DATA0` | 传输 BGD，并在 send list 0 提供 BGRSP |
| 可选后续优化 | `0x08 DATA` | 使用当前 send list |

第一阶段固定使用 `DATA0`。

后台传输期间必须继续发送实时前台周期，不能暂停 HPF 位置采样。

### 5.2 MCU 请求寄存器

沿用当前四个 16-bit 输入：

| FPGA 输入 | 位宽 | 定义 |
|---|---:|---|
| `EncRequestControl` | 16 | 命令、协议选择、取消 |
| `EncRequestAddr` | 16 | BG 地址 `[15:0]` |
| `EncRequestDataL` | 16 | READ word count、WRITE word 或 NOP 数据 |
| `EncRequestDataH` | 16 | `bit[7:0]` 为 BG 地址 `[23:16]` 或 NOP 数据 |

`EncRequestControl`：

| 位 | 名称 | 行为 |
|---:|---|---|
| 0 | `Abort/ClrFault` | 尚未进入 BUSY 时请求取消 |
| 1 | `ReadPar` | 启动 READ |
| 2 | `WritePar` | 启动 WRITE |
| 3 | `BgNop` | 启动调试 NOP |
| 4–14 | Reserved | 必须为 0 |
| 15 | `Endat3Sel` | 1 选择 EnDat 3 |

约束：

- `ReadPar`、`WritePar`、`BgNop` 最多只能有一位为 1。
- 参数寄存器先写，控制寄存器最后写。
- 启动位必须作为单笔事务采集，不能因电平持续而重复触发。
- MCU 必须清除启动位后，才能提交下一笔事务。

### 5.3 BGREQ 48-bit 编码

```verilog
READ:
bg_req = {8'h02, bg_address[23:0], 8'h00, word_count};

WRITE:
bg_req = {8'h03, bg_address[23:0], write_word[15:0]};

NOP:
bg_req = {8'h01, echo_payload[39:0]};
```

- `word_count` 范围为 0 到 3。
- WRITE 一次只写一个 16-bit word。
- NOP 的 40-bit payload 由 DataH 低 8 位、DataL 和 RequestAddr 组成。

### 5.4 地址格式

```text
bg_address[15:0]  = EncRequestAddr
bg_address[23:16] = EncRequestDataH[7:0]
```

该地址是 16-bit word address，不是 byte address。

### 5.5 MCU 响应寄存器

| FPGA 输出 | 定义 |
|---|---|
| `EncResponseStatus` | EnDat3 后台事务状态；由 `T_EncBgRespStatus` 解释 |
| `EncResponseAddr` | `BGRSP[47:32]` |
| `EncResponseDataL` | `BGRSP[15:0]` |
| `EncResponseDataH` | `BGRSP[31:16]` |

软件组合：

```c
uint64_t response =
    ((uint64_t)response_addr << 32) |
    ((uint64_t)response_data);
```

物理寄存器名仍为 `EncResponseStatus`，但必须按协议选择解释：

- 传统编码器路径：`T_EncRespStatus`
- EnDat3 后台路径：`T_EncBgRespStatus`
- MCU 通过 `FPGA_tGetEncBgRespStatus()` 读取 EnDat3 后台状态

`T_EncBgRespStatus` 位定义：

| 位 | 名称 | 含义 |
|---:|---|---|
| 0 | `BG_RSP_VALID` | 当前状态和数据对应一笔已完成事务 |
| 1 | `BG_BUSY` | 后台事务进行中 |
| 2 | `BG_REQ_QUEUED` | FPGA 已接受请求 |
| 3 | `BG_READ_BUSY` | 当前/最近完成事务类型为 READ |
| 4 | `BG_WRITE_BUSY` | 当前/最近完成事务类型为 WRITE |
| 5 | `BG_HANDLER_ERROR` | handler ERR 或本地非法请求 |
| 6 | `BG_EXEC_ERROR` | 编码器执行命令出错 |
| 7 | Reserved | 前台错误通过独立 CRC/timeout/framing 输出传递 |
| 8 | `BG_ERROR_CODE_VALID` | BGRSP word0 可作为错误码 |
| 9 | `BG_ABORTED` | host-side abort/recovery 完成 |
| 10–13 | Transaction ID | 最近开始或完成事务的 4-bit 序号 |
| 14–15 | Reserved | 保留 |

最终位定义必须同步更新 Verilog、MCU C 类型定义和文档。

### 5.6 公共编码器兼容输出

`EncoderTop` 的公共接口仍兼容 AbsEncoder，但 EnDat3 不提供以下
AbsEncoder/Tamagawa 专属语义：

```text
o_almc              = 0
o_status_field      = 0
o_enc_id            = 0
o_data_error        = 0
o_frame_on_fault    = 0
o_full_abs_position = 0
```

这些端口保留在公共接口中，便于上层协议无关；不得将 Master `status`、
HPF.STATUS 或 LPH.NLPF 映射回 ALMC/status field。

## 6. FPGA 实现

### 6.1 新增 `e3_bg_ctrl`

建议位置：

```text
src/Encoder/EnDat3/fpga/basic/e3_bg_ctrl.v
```

职责：

1. 检查命令合法性、读写互斥、地址和 word count。
2. 将 120 MHz 请求安全交给 100 MHz 域。
3. 组装 48-bit BGREQ。
4. 保持 `bg_start`，直到 `bg_if_state` 接受请求。
5. 固定设置 `bg_wait_rsp=1`。
6. 处理 IDLE、REQ、RSP 和 ERR。
7. 记录 `bg_err_exec`、BGRSP 和事务类型。
8. 将完成数据和状态返回 120 MHz 域。

`e3_bg_ctrl` 的适配状态机实际为：

```text
ST_IDLE
 -> ST_WAIT_ACCEPT
 -> ST_WAIT_RESULT
 -> ST_WAIT_RELEASE
 -> ST_IDLE

abort path:
ST_WAIT_ACCEPT/ST_WAIT_RESULT
 -> ST_WAIT_ABORT
 -> ST_WAIT_RELEASE
```

官方 `e3_bg_handler.bg_if_state` 是独立状态：`IDLE/REQ/RSP/ERR`。
不得将两组状态名混用。

### 6.2 请求 CDC

禁止直接将 48-bit 请求分别同步。

采用带确认 toggle：

```text
120 MHz                       100 MHz
lock bg_req
toggle request  ----------->  sync + edge detect
hold data unchanged            latch complete bg_req
             <------------  ack toggle
clear request slot
```

源端在收到 ack 前不得修改请求数据。

### 6.3 响应 CDC

100 MHz 侧在 BGRSP 完成时锁存：

- 48-bit BGRSP。
- 执行错误。
- handler state。
- 事务类型和事务序号。

然后翻转 `done_toggle`。120 MHz 侧同步后一次性复制到 MCU 输出，并返回
`ack_toggle`。收到 ack 前不得覆盖响应槽。

### 6.4 启用官方 BG Handler

在 `EnDat3` 实例化 `e3_master_core_top` 时显式设置：

```verilog
.G_IMPL_REQ_HANDLER(1)
```

连接：

- `i_en_bg_handler`
- `i_bg_req`
- `i_bg_wait_rsp`
- `i_bg_start`
- `i_bg_abort`
- `o_bg_if_state`
- `o_bg_err_exec`
- `o_bg_rsp_update`

不修改官方 `e3_bg_handler.vhd` 的协议逻辑。

### 6.5 修改 `e3_rsp_parser_32`

增加输入：

```verilog
input wire i_bg_rsp_update
```

增加输出：

```verilog
output reg       o_bg_rsp_frame_wr;
output reg [47:0] o_bg_rsp;
```

要求：

- 只在 LPF 第二个 32-bit word 产生完成脉冲。
- FID 必须为 BGRSP。
- `LPFV` 必须有效。
- CRC 必须正确。
- `i_clear` 清除本地有效状态。
- 现有 HPF 位置输出时序不变。

### 6.6 `e3_fg_ctrl` 与 `EnDat3` 集成

`EncoderTop` 不再直接生成 EnDat3 request。由 `e3_fg_ctrl` 输出：

```text
后台活动：endat3_req = {16'h0000, 8'h00}
后台空闲：当前前台策略
```

`EnDat3` 汇合前台、后台、时钟、解析和状态模块。后台事务状态经过
`EncoderSwitch` 的统一协议选择后连接 MCU 寄存器；实时位置仅进入
`encoder_sw`。

### 6.7 `EncoderSwitch`

保持当前只使用 FIFO 状态的读取方式：

```verilog
assign fifo_rd_req = use_endat3_rd && !buf_fifo_empty;
```

不得重新加入 `wr_toggle`、`rd_toggle_sync` 或 `rd_pending`。

实时位置 FIFO 固定为：

```verilog
fifo_data_in = {position[31:0], multiturn[15:0]};
```

- 位宽：48
- 深度：4
- show-ahead：ON
- `position = fifo_data_out[47:16]`
- `multiturn = fifo_data_out[15:0]`

ALMC、status field、encoder ID、后台响应、错误信号不进入该 FIFO。

### 6.8 前台状态同步

`e3_fg_status_sync` 将官方 Master `status[7:0]` 从 100 MHz 同步到 120 MHz。
输出四位错误向量：

```text
o_fg_error = {STROBE, WATCHDOG, PHY, CRC}
```

这些输出供 `EnDat3` 和 `EncoderSwitch` 使用：

- CRC -> `o_crc_err`
- watchdog -> `o_err_timeout`
- PHY/STROBE -> `o_framing_error`

`o_response_status` 不包含上述前台错误。

## 7. MCU 软件实现

### 7.1 扩展 `ENC_Endat3`

增加后台状态：

```text
BG_IDLE
BG_START_READ
BG_WAIT_READ
BG_START_WRITE
BG_WAIT_WRITE
BG_START_NOP
BG_WAIT_NOP
BG_START_VERIFY
BG_WAIT_VERIFY
BG_WAIT_ABORT
BG_DONE
BG_ERROR
```

只允许一个在途事务。

### 7.2 API

```c
E_EncEndat3BgStatus ENC_Endat3_Nop(
    T_EncEndat3* instance,
    uint64 pattern);

E_EncEndat3BgStatus ENC_Endat3_ReadWords(
    T_EncEndat3* instance,
    uint32 word_address,
    uint8 word_count,
    uint16* words);

E_EncEndat3BgStatus ENC_Endat3_WriteWord(
    T_EncEndat3* instance,
    uint32 word_address,
    uint16 word);
```

返回状态至少包括 `OK`、`BUSY`、`BAD_ARGUMENT`、`EXEC_ERROR`、
`COMM_ERROR`、`ACCESS_DENIED`、`TIMEOUT` 和 `VERIFY_ERROR`。

### 7.3 写寄存器顺序

1. 写地址。
2. 写数据。
3. 最后写控制字。

控制字最后写入作为请求提交点，避免 FPGA 采集半更新参数。

### 7.4 避免重复消费响应

使用 4-bit 事务 ID：

- `status[10:13]` 携带最近开始或完成事务的 ID。
- 接受合法请求和本地拒绝请求都必须递增同一个 FPGA ID。
- 新请求开始时清除上一事务的 handler/execution/aborted/error-code metadata。
- MCU 捕获提交前 ID，并且只消费 ID 已变化且 `VALID=1` 的响应。

### 7.5 READ 规则

- 地址限制为 24-bit。
- word count 只允许 0 到 3。
- 所有地址必须属于同一有效内存区。
- 只解析请求声明数量的返回 word。
- 访问受保护区域时返回 `ACCESS_DENIED`。

### 7.6 WRITE 规则

- 一次只写一个 16-bit word。
- 成功后必须 READ 验证。
- 原因不明确时不得自动重试 WRITE。
- 编码器已进入 BUSY 后，不能认为写入必然未执行。
- 非易失性写入必须受运行模式和写次数约束。
- RECONFIGURE 第一阶段不开放。

## 8. 错误处理

### 8.1 执行错误

`BG_EXEC_ERROR=1` 时：

1. 结束当前事务。
2. 读取 BGRSP word0 错误码。
3. 返回分类结果。
4. 等待 handler IDLE 后允许下一笔请求。

重点错误码：

| 错误码 | 含义 |
|---:|---|
| `0x1101` | opcode 不支持 |
| `0x1102` | 参数非法 |
| `0x1103` | 命令顺序错误 |
| `0x1104` | 访问权限不足 |
| `0x1105` | 地址非法 |
| `0x1106` | 编码器不支持后台 |
| `0x1200` | 内部错误 |
| `0x1201` | 内部存储器错误 |

### 8.2 通信错误

CRC、PHY、WD 或 strobe error 时：

- 通过独立 `crc_err/framing_error/err_timeout` 接口传递，
  不写入 `o_response_status`。
- PHY 和 strobe 合并为 framing error；EnDat3 的公共 `data_error` 固定为 0。
- 保留最后一个已确认结果和序号。
- 仅在从未观察到 BUSY 时才允许 Abort 后重发。
- 进入 BUSY 后禁止自动重发 WRITE。

### 8.3 Abort

- 只保证在编码器尚未进入 BUSY 时可以取消。
- Abort 后 `bg_if_state` 必须回到 IDLE。
- 状态已进入 RSP/BUSY 时，应等待完成。
- 若 host-side handler 处于 ERR/RSP 且 abort 无法推进，则 FPGA 可短脉冲
  `clear_bg_override` 复位 host-side BG handler。
- 编码器中已开始执行的 WRITE 不能被保证撤销。
- fault clear 时不得直接丢弃 active transaction；MCU 必须先进入
  `BG_WAIT_ABORT`，等待 BUSY/QUEUED 清除或 ABORTED 后才能重置状态。
- 复位必须清除 toggle、valid、busy、序号和响应槽。

### 8.4 超时

官方不保证所有后台命令统一的最大处理时间。

建议：

- NOP/READ：约 100 ms 诊断超时。
- WRITE：数百毫秒到秒级诊断窗口。
- AUTH 等未来命令需单独支持最长约 10 秒。
- 超时不自动重发 WRITE。
- timeout/通信错误先输出 abort；若无法安全终止，再复位 host-side
  BG handler 或停止后台操作。
- 恢复完成前不得接收下一笔事务。

## 9. 分阶段开发任务

### 阶段 0：设计冻结

- [x] 确认请求控制位和响应状态位。
- [x] 确认地址为 24-bit word address。
- [x] 确认第一期只支持 NOP、READ、WRITE。
- [ ] 确认测试编码器支持后台及 DATA0 BGRSP。
- [ ] 确认允许写入的测试地址和恢复方法。

出口条件：FPGA、MCU 和测试均使用同一接口契约。

### 阶段 1：BGRSP 观测

- [x] 显式启用 `G_IMPL_REQ_HANDLER=1`。
- [x] 暴露 `bg_if_state`、`bg_err_exec`、`bg_rsp_update`。
- [x] 在响应 parser 中增加 `o_bg_rsp_frame_wr`。
- [ ] 验证 CRC error 和非 BGRSP LPF 不产生完成事件。

出口条件：现有 HPF 位置采样不受影响，BGRSP 事件单次且准确。

### 阶段 2：后台控制器

- [x] 新增 `e3_bg_ctrl.v`。
- [x] 实现 BGREQ 编码。
- [x] 实现 120/100 MHz toggle-ack 请求握手。
- [x] 后台活动时切换 DATA0。
- [x] 实现 abort、handler ERROR 和 busy 状态。

出口条件：状态可完成 `00 -> 01 -> 10 -> 00`。

### 阶段 3：响应映射

- [x] 实现 48-bit BGRSP 和状态返回握手。
- [x] 连接 MCU 四个响应寄存器。
- [x] 增加事务序号或一次性响应机制。
- [x] 实现模式切换和复位清空。

出口条件：连续事务无重复、错位或旧数据。

### 阶段 4：NOP

- [x] 增加 MCU NOP API。
- [x] 发送 echo 请求。
- [x] 实现 BGRSP echo 比较。
- [x] 实现重复命令和双命令拒绝。

出口条件：连续 100 次 NOP 无丢失。

### 阶段 5：READ

- [x] 实现 0、1、2、3 word READ。
- [x] 解析错误码。
- [ ] 在真实编码器上测试合法只读地址。
- [ ] 测试非法地址和权限错误。

出口条件：返回数据数量和顺序正确。

### 阶段 6：WRITE 和校验

- [x] 实现单 word WRITE。
- [x] 写后自动 READ 验证。
- [x] 禁止 BUSY 后自动重发。
- [ ] 在真实编码器上验证复位和断电恢复流程。

出口条件：测试地址写入并回读一致。

### 阶段 7：产品集成

- [ ] 集成电子标签和电机参数读取。
- [ ] 保持 62.5 µs 前台周期。
- [ ] 更新故障诊断、API 文档和参数接口。
- [ ] 评估是否需要 DATA 优化。

出口条件：位置控制、初始化和故障处理均保持稳定。

## 10. RTL 测试矩阵

| 编号 | 场景 | 通过标准 |
|---|---|---|
| T01 | 无后台事务 | HPF 位置持续更新 |
| T02 | NOP | echo 完全一致 |
| T03 | BG 状态转换 | `IDLE -> REQ -> RSP -> IDLE` |
| T04 | READ 1 word | 返回 word0 |
| T05 | READ 2/3 words | 顺序正确 |
| T06 | WRITE/read-back | 写入值一致 |
| T07 | LPF CRC error | 不更新 BGRSP |
| T08 | 非 BGRSP FID | 不产生后台完成 |
| T09 | Abort before BUSY | 成功取消 |
| T10 | Abort after BUSY | 等待执行，不非法重发 |
| T11 | 双命令 | 拒绝 |
| T12 | 连续事务 | 不丢失、不重复 |
| T13 | 协议切换 | 不读取旧模式数据 |
| T14 | reset | 状态、valid、toggle 清零 |
| T15 | 前台通信错误 | 冻结后台成功状态 |
| T16 | 100/120 MHz CDC | 无直接多位跨域 |
| T17 | 后台压力测试 | HPF 更新不中断 |

## 11. Quartus 验证

- [x] Quartus 23.1 Analysis & Synthesis 无新增错误。
- [x] 官方 VHDL 文件未被修改。
- [x] BG handler 已实例化并参与综合。
- [ ] 62.5 µs 周期内无新增 strobe error。
- [x] 100 MHz 与 120 MHz 仍为异步时钟组。
- [x] 48-bit 请求/响应通过 toggle-ack 跨域。
- [x] `rdempty`/`wrfull` 分别只在读/写时钟域使用。
- [ ] TimeQuest 无本变更引入的未解释违例。
- [ ] LE、M9K 和 Fmax 满足资源约束。
- [ ] 使用 Quartus 24.1 重复 A&S、fitter 和 timing。

## 12. 软件验证

- [x] 地址超过 24-bit 时由软件拒绝。
- [x] word count 大于 3 时由软件/FPGA 拒绝。
- [x] READ/WRITE/NOP 同时启动由 FPGA 拒绝。
- [x] busy 时不接受第二笔事务。
- [x] 响应事务 ID 与请求 ID 分离比较。
- [x] READ 只消费请求的 word 数量。
- [x] WRITE 进入 READ verify。
- [x] 新请求清除旧 completion error metadata。
- [x] 通信错误与执行错误分类。
- [x] WRITE BUSY 后不自动重试。
- [ ] 上述用例由当前分支的 unit test runner 实际执行通过。

## 13. 硬件调试

SignalTap 最少观察：

```text
bg_req[47:0]
bg_start
bg_abort
bg_if_state[1:0]
bg_rsp_update
bg_err_exec
bg_rsp[47:0]
bg_rsp_frame_wr
bg_rsp_valid
front_request_code[7:0]
master_status[7:0]
```

同时记录：

- NOP/READ/WRITE 完成时间。
- BG BUSY 时 HPF 是否连续。
- BGRSP、HPF valid、位置更新的相对时序。
- CRC/PHY/WD 后的 BG 状态。

## 14. 风险与缓解

| 风险 | 缓解 |
|---|---|
| 继续使用 `0x0C CLEAR` | BG 活动时切换 DATA0 |
| HPF valid 被当作 BG valid | 使用 BGRSP final word |
| 直接同步 48-bit 总线 | toggle-ack 握手并保持稳定 |
| 启动位持续有效 | 单笔接收和事务序号 |
| 自动重发 WRITE | 进入 BUSY 后禁止重发 |
| 后台数据进入位置 FIFO | 保持独立响应通道 |
| 集成 registerblock 造成双接口 | 第一阶段只使用底层 handler |
| 复位遗留 valid | 清除 toggle、响应和序号 |
| fault clear 遗弃 active BG | 先 abort/recover，再允许重新初始化 |
| 新事务继承旧 error bit | 新请求清除 completion metadata |

## 15. 最终完成标准

- [ ] NOP echo 成功。
- [ ] READ 读取 1 到 3 个 word 成功。
- [ ] WRITE 与 read-back 一致。
- [ ] 后台期间 HPF 位置采样不中断。
- [ ] 每笔请求只产生一个完成事件。
- [ ] 参数、执行和通信错误可区分。
- [ ] 非法命令和非法地址被拒绝。
- [ ] WRITE 不会自动重复。
- [ ] BGREQ/BGRSP 无无握手 CDC。
- [ ] Quartus synthesis、fitter、timing 通过。
- [ ] 软件测试和硬件测试通过。
- [ ] Verilog、MCU 接口定义和文档同步。

## 16. 后续功能

第一期完成后再评估：

- AUTH、PROTECT、SETPASS。
- RECONFIGURE。
- 电子 ID 标签和电机参数读取。
- 多 word WRITE 序列。
- Bus mode 多节点。
- 官方 `e3_master_memif` 兼容接口。

以上功能不得阻塞 READ/WRITE 最小可用版本。
