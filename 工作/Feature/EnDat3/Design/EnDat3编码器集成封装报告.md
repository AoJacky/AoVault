# EnDat3 编码器集成封装报告

> 依据当前分支 `dev_Endat3`（FPGA 仓库 HEAD `bd7b403e`）整理。
> SW 仓库当前分支：`Release_EP200_SecureBoot`（HEAD `1d136890`）。

---

## 1. 背景与问题

- FPGA 侧在 `dev_Endat3` 分支上完成了 EnDat3（EnDat 3 单圈 32bit 位置）基本协议主站集成，与原有 AbsEncoder(ServoSense/SmartAbs) 协议并存，通过协议选择位切换。
- 已知关联问题：EnDat3 位置为 **32bit（CPR≈2^32）**，与原 23bit 位置链路的 `SpdCoef`（1966080，按 CPR=2^23 标定）失配，速度读数整体偏大 512 倍。最终在顶层用 `SpeedSclEff = use_endat3 ? 3840 : SpeedScl` 处理，不改写 `WriteReg1.v` 的 AbsEncoder 默认值。测速尖峰/PHY error 的完整定位与最终参数见**第 8 节**。

## 2. 提交历史（`dev_Endat3` 分支 EnDat3 相关）

| 提交 | 说明 |
|---|---|
| `007f6012` | add EnDat3 srcs（首次导入 HEIDENHAIN EnDat3 源码） |
| `6fedd179` | change signal names in e3_master_basic_top module for clarity |
| `9187061e` | add e3_rsp_parser_32.v to project for EnDat3 basic protocol |
| `d5f65f88` | Refactor e3_master_basic_top and EncoderTop for improved clarity and functionality |
| `a39ea33b` | fix encoder protocol selection and configuration parameters |
| `d2f172d7` | update EnDat3 request and position bit selection |
| `07bc3fa5` | 1.Change top.v Endat3Tx and AbsTx. 2.Change encoderswitch function（含新增 `core/encoder_sw.v`、`encoder_sw_bb.v`、qsf 修改） |
| `e928223d` | Update encoder configuration and data handling for EnDat3 and Abs protocols |
| `bd7b403e` | update the enablde condition of endat3（当前 HEAD） |

## 3. 文件清单与模块封装

### 3.1 EnDat3 源码目录（`src/Encoder/EnDat3/`）

```
EnDat3/
├── fpga/
│   ├── basic/                      ← 本项目实际使用的 Verilog 封装
│   │   ├── e3_master_basic_top.v   HEIDENHAIN 版权 Verilog 翻译（File Version: 2）
│   │   └── e3_rsp_parser_32.v     32bit 响应解析（HPF/LPH/LPF、CRC8、帧完成）
│   ├── quartus/e3_master_pll.vhd
│   ├── spi/e3_master_memif_spi_top.v
│   └── uc/e3_master_memif_uc_top.v
└── master/                         HEIDENHAIN 原始 VHDL IP（三变体）
    ├── e3_master/                  e3_master.vhd 及 phy/fsm/sync/watchdog 等子模块 + sha1_checksum.txt
    ├── e3_master_memif/
    ├── e3_master_memif_spi/
    └── e3_master_memif_uc/
```

- master 下为 HEIDENHAIN 原始 VHDL IP（含 SHA1 校验清单），`fpga/basic` 是自主的 Verilog 顶层封装，仅用 `e3_master` 主站 + 自写 `e3_rsp_parser_32`，未启用 memif/spi/uc 变体。

### 3.2 `e3_master_basic_top.v`（EnDat3 主站封装）

- 参数：`G_IMPL_REQ_HANDLER=0`、`G_IMPL_WATCHDOG=1`、`G_IMPL_RUNTIME=1`、`G_CLK_WIDTH=5`、`G_RSP_WIDTH=2`。
- 内部结构：
  1. `clock_reset`（PLL）：由 50MHz `clk_pll` 生成 `clk_sys`（100MHz）+ `clk_rxtx`（200MHz）双时钟域。
  2. `i_start` 沿 → toggle 同步 → `clk_rxtx` 域重建单周期 start 脉冲。
  3. `e3_master`（VHDL IP 例化）处理 PHY（Manchester 收发）、HPF/LPH/LPF 帧。
  4. `e3_rsp_parser_32`（clk_sys 域）解析 32bit 位置/状态/CRC，输出 `o_hpf_st[31:0]`、`o_hpf_mt`、CRC error 标志、`o_rsp_frame_wr`。
- 关键配置输入（EncoderTop 中固定，最终值）：`i_cfg_clkdiv=5'd16`、`i_cfg_dec_0..3=10,18,19,27`、`i_cfg_wd_timeout=16'd4000`（40µs）、`i_enable=1`、bus/bg 相关一律关闭。
- 时钟（最终值）：`clock_reset` 的 PLL 参考输入改为 50MHz `ClkIn`（`e3_master_pll.vhd`：c0=100MHz `clk_sys`、c1=200MHz `clk_rxtx`）；模块输入 `clk` 仍为 120MHz，仅用于 `i_start` 边沿检测。编码器波特率 = 200MHz / 16 = 12.5MHz。

### 3.3 `e3_rsp_parser_32.v`（32bit 响应解析器）

- CRC8（poly 0xA7，bit_reverse）三组计算：HPF、LPH、LPF，各自给出 `*_crc_ok` 与 `*_crc_error`。
- HPF（第 3 个 32bit 字）：填 `o_hpf_st/o_hpf_mt/o_hpf_status/o_hpf_crc`；**CRC 通过时置 `o_rsp_frame_wr`**（见工作树未提交改动，原在 LPF 分支）。
- LPH：解析 `o_lph_status/o_lph_nlpf/o_lph_reserved`。
- LPF（第 2 个 32bit 字）：解析 `o_lpf_valid/o_lpf_fid/o_lpf_bgrsp/o_lpf_crc`（不再产生 frame_wr，见 8.2）。

### 3.4 `EncoderTop.v`（顶层封装：Abs + EnDat3 双路）

```
i_enc_request_control[15]: 协议选择 = use_endat3（0=AbsEncoder, 1=EnDat3 basic）
├─ AbsEncoder（原有）          StartPulse 门控为 (i_encoder_start && !use_endat3)
├─ e3_master_basic_top（EnDat3）
│     i_req = {16'h0000, 8'h0C}（position-value 请求，缩短 LPF 帧）
│     .clk = i_clk（120MHz，start 同步）, .clk_pll = i_clk_pll（50MHz，EnDat3 PLL）
│     .i_start = i_encoder_start, .i_sdin = i_rxd
│  └─ EncoderSwitch（双路 mux + 143bit 异步 FIFO encoder_sw）
│        write 域 clk_endat3（=o_clk_sys，EnDat3 sys 时钟）
│        read  域 i_clk（120M）
│  └─ o_position[31:0] = use_endat3 ? endat3_hpf_st[31:0] : abs_enc_data
└─ 统一输出 o_*（status/addr/data_l/data_h/position/multiturn/id/almc/...）
```

- EnDat3 通道到统一接口的映射（EncoderTop.v:232-248，**当前为工作树未提交版本**）：
  - `o_enc_response_status = {8'd0, endat3_lph_status}`
  - `o_enc_response_addr   = {8'd0, endat3_lpf_fid}`
  - `o_enc_response_data_l/h = endat3_lpf_bgrsp[15:0] / [31:16]`
  - `o_encoder_done/o_data_valid/o_crc_done = endat3_rsp_frame_wr`
  - `o_position[31:0] = endat3_hpf_st[31:0]`
  - `o_crc_err = endat3_hpf_crc_error`
- **关键：`o_position` 已改为 32bit `[31:0]`**（EnDat3 单圈 2^32 位置分辨率）。注意：
  - 已提交版本(HEAD)的位置抽取是 `endat3_hpf_st[31:9]`（23bit），done/data_valid 是 `endat3_rsp_frame_wr && endat3_lpf_valid`，crc_err 是三组 CRC error 相或——这些在未提交 diff 中改成了 32bit 全宽 + 仅 `hpf_crc_error`。
  - `EncoderTop.v` 的 `o_position[22:0]→[31:0]`、`abs_enc_data/position_sel/endat3_position [31:0]` 均为工作树未提交改动。

### 3.5 `EncoderSwitch.v`（协议汇聚 + 侧时钟域 FIFO）

- 143bit 异步 FIFO（`core/encoder_sw` dcfifo，写 100M/EnDat3 sys 域、读 120M 域），FIFO 在 `!i_use_endat3` 时被 aclr 复位。
- 字段位映射（143bit，工作树版本）：`[142:127] status, [126:111] addr, [110:95] data_h, [94:79] data_l, [78] encoder_done, [77:46] position(32), [45:30] multiturn, [29:22] id, [21:14] almc, [13:6] status_field, [5] data_error, [4] crc_done, [3] crc_err, [2] err_timeout, [1] framing_error, [0] frame_on_fault`。
- **读侧为“每帧单次读”**（最终版）：写侧把 `i_endat3_data_valid` 上升沿转成 toggle，同步到 120MHz 域后用 `rd_toggle_sync[2]^rd_toggle_sync[1]` 产生一个周期 `rd_pending`；再与 `!buf_fifo_empty` 相与产生单周期 `rdreq`。`fifo_data_out_r` 只在 `rdreq` 时更新并保持到下一帧，避免连续读把 `q` 推进到旧条目/无效数据。`fifo_data_out_valid` 因此是每帧一个 120MHz 单周期脉冲。
- 位置/status 等由 `i_use_endat3` 二选一输出；`fifo_data_out_valid` 作为 EnDat3 的 done/data_valid/crc_done。

### 3.6 顶层 `PmsmCtrlTop_Mars.v` 引脚与协议使能

- 新增端口：`Endat3Rx`、`Endat3Tx`、`Endat3TxEn`（另有 `AbsRx/AbsTx/AbsTxEn`）。
- 协议选择/数据与方向（PmsmCtrlTop_Mars.v:1129-1134）：
  ```
  assign use_endat3   = EncRequestControl[15];
  assign EncoderRx    = use_endat3 ? Endat3Rx : AbsRx;
  assign AbsTxEn      = !use_endat3 && EncoderTxEn && PowerInitDone;
  assign AbsTx       = !use_endat3 ? EncoderTx : 1'b0;
  assign Endat3TxEn   = use_endat3 && EncoderTxEn && PowerInitDone;
  assign Endat3Tx     = use_endat3 ? EncoderTx : 1'b0;
  ```
  即 `use_endat3` 位由 EncRequestControl 的 bit15 决定；发送方向使能需 `PowerInitDone`。
- 位置链路参数（工作树未提交改动）：`ENCRES=23→32`，`RESBIT = 32-ENCRES = 0`；`AbsAngle/EncData23` 改为 `[ENCRES-1:0]`；MCU 回读 `Data7 = {RESBIT, AbsAngle[ENCRES-1:16]}`；`PosErrCalc.DeltaPos = {{RESBIT{...}},DeltaPos}`。
- `McuInterface` 输出 `EncRequestControl[15:0]`（来自 `WriteReg1` 寄存器 0x026，见下）。

### 3.7 `WriteReg1.v`（MCU 写寄存器 → 协议控制）

- 复位默认 `EncRequestControl <= 0`（Abs 路径）。
- 地址 `0x026`：`EncRequestControl <= Data` —— **bit15 不再由 FPGA 强制**，完全由 MCU 下发：
  - MCU `T_EncReqCmd` 增加 `Endat3Sel`（bit15）；
  - `ENC_vMainFunction()` 的 EnDat3 分支在协议和编码器类型同时匹配时置 bit15=1；
  - 其他情况 bit15=0，FPGA 保持 AbsEncoder 路径；
  - 不能放在 `ENC_vInit()`：`FuncCompInit()` 先于 `FpgaCompInit()`，
    `FPGA_vInit()` 的 `memset(&tCtrlCommand, 0, ...)` 会把初始化阶段写入的 bit15 清掉。

## 4. 与 App（MCU/FW）的接口现状

- **SW 侧 `Release_EP200_SecureBoot` 尚未枚举 EnDat3 协议**：`CFG_Generic.h` `E_EncProtocol` 仅 `ENC_PROTOCOL_SVSENSE`、`ENC_PROTOCOL_SMART_ABS`；`fpga.config.c:143-153` 仅按这两个协议选 FPGA0/1 镜像；`PROC_FUNC_Protection.c:166` 仅按 `u16EncProtocol(FPGA_FBK_ENCPROTOCOL)` 区分两种协议。
- MCU 通过 `FPGA_FBK_ENCPROTOCOL`（segment 0x35，只读回读）与寄存器 `0x026`（写 EncRequestControl）操作 FPGA。0x026 不是标准 API，而是底层 FPGA 寄存器写路径。
- 若要 FPGA 永久走 EnDat3，MCU 需在初始化写 `0x026`（bit15=1）；若"协议由参数切换"，则需在 FW 侧新增 EnDat3 协议枚举/参数/默认编码器类型（当前无）。

## 5. 已提交 vs 未提交改动汇总（dev_Endat3 工作树）

### 5.1 已提交（HEAD `bd7b403e`）
- EnDat3 源码导入 + basic 封装 + 解析器
- 协议选择位 `i_enc_request_control[15]`、EnDat3/Abs 双路例化与 EncoderSwitch 汇聚
- 顶层 Endat3Tx/Endat3TxEn/AbsTx 使能门控与 `PowerInitDone`

### 5.2 工作树未提交（与你正在排的 "速度×512" 问题直接相关）
| 文件 | 改动 |
|---|---|
| `core/encoder_sw.v` / `encoder_sw_bb.v` | dcfifo 位宽 134→143（容纳 32bit 位置） |
| `route_Mars/PmsmCtrlTop_Mars.qsf` | EnDat3 相关实例/SignalTap 节点；50MHz PLL 方案 |
| `src/Encoder/EnDat3/fpga/basic/e3_rsp_parser_32.v` | `o_rsp_frame_wr`：从 LPF 分支移到 **HPF CRC_OK 分支** |
| `src/Encoder/EnDat3/fpga/basic/e3_master_basic_top.v` | 新增 `clk_pll` 输入；`clock_reset.clk_in` 接 50MHz；`clk` 仍 120MHz 做 start 同步 |
| `src/Encoder/EnDat3/fpga/quartus/e3_master_pll.vhd` | 50MHz 输入：c0=100MHz（6/12）、c1=200MHz（3/12） |
| `src/Encoder/EncoderTop.v` | 位置 [31:0]；请求码 0x0C；`cfg_clkdiv=16`、`dec=10/18/19/27`；看门狗 4000；新增 `i_clk_pll` |
| `src/Encoder/EncoderSwitch.v` | 位置 32bit；FIFO 143bit；每帧单次读 + 数据保持 |
| `src/McuInterface/RWReg/WriteReg1.v` | **未改**（保持 1966080，供 AbsEncoder）；EnDat3 3840 由顶层 `SpeedSclEff` 强制 |
| `src/MotorCtrl/FeedbackHandler/PosSpdCal/EncDeltaCalu.v` | `N=32`；MecAng 各 EncResMode 统一取 `[MSB:MSB-15]` 16bit |
| `src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v` | `ENCRES=32`、`RESBIT=0`；`SpeedSclEff`、`PosSpdCoefEff`；`i_clk_pll(ClkIn)`；NotchFlt 链临时注释、`LpCtrlToqCmd` 接 `ToqCmdLpf` |
| `route_Mars/Hex2bin/fpga550_400V.bin` / `output_file_400V.hexout` | 重新编译生成 |

- 未跟踪：`route_Mars/stp1.stp`（SignalTap）。

## 6. 风险与待办

1. **SpdCoef/SpdScl 标定**：EnDat3 由顶层 `SpeedSclEff` 强制 3840，AbsEncoder 仍使用 MCU 下发的 `SpeedScl`；不要再通过修改 `WriteReg1.v` 默认值来标定 EnDat3。
2. **`o_rsp_frame_wr`（HPF CRC_OK）**：已实测验证；与 EncoderSwitch 每帧单次读/数据保持配合工作。若后续改回 LPF 触发，需重新验证位置采样时序。
3. **200MHz `clk_rxtx` 时序**：Cyclone 10 LP 上需确认 Fmax 余量；若不足可考虑 150MHz + `cfg_clkdiv=12`（波特率仍 12.5MHz）作为折中。
4. **FW 侧无 EnDat3 协议枚举**，MCU API/参数层面目前无法声明 EnDat3；0x026 是底层寄存器通路。
5. HEIDENHAIN master VHDL 为受版权保护 IP，集成/交付需符合其许可（SHA1 校验文件已随附）。本次未修改 HEIDENHAIN IP，只改了 Quartus PLL 配置文件 `e3_master_pll.vhd` 和自写 Verilog 封装。

## 7. 相关文件速查

- `src/Encoder/EnDat3/fpga/basic/e3_master_basic_top.v` / `e3_rsp_parser_32.v`
- `src/Encoder/EnDat3/master/e3_master/*.vhd`（HEIDENHAIN IP）
- `src/Encoder/EncoderTop.v`、`src/Encoder/EncoderSwitch.v`
- `core/encoder_sw.v`、`core/encoder_sw_bb.v`
- `src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v`（1091/1129-1134/顶层 EnDat3 引脚）
- `src/McuInterface/RWReg/WriteReg1.v`（0x026 协议选择）
- `src/MotorCtrl/FeedbackHandler/PosSpdCal/EncDeltaCalu.v`
- `route_Mars/PmsmCtrlTop_Mars.qsf`、`route_Mars/Hex2bin/*`

---

## 8. 测速尖峰问题定位与最终方案（2026-11）

### 8.1 现象

- EnDat3 下速度存在大量毛刺；100rpm 时上下偏差最大约 60rpm。
- SignalTap 中 `EncDeltaCalu.DeltaData` 偶尔为 0，同一时刻 `o_status` 出现：
  - `0x10`：bit4 = Strobe error（start 到来时上一帧还没收完）
  - `0x05`：bit2 = PHY error（Manchester/字节解码失败）
  - `0x09`：bit3 = Watchdog error（HPF 未在超时内完成）

### 8.2 根因链

1. **位置系数与 32bit 位置不匹配**
   - EnDat3 位置按整圈 2^32 使用，`SpeedScl` 必须为 `1966080/512 = 3840`。
   - 原 `WriteReg1.v` 默认 1966080，且 MCU 可能通过 0x007/0x008 覆盖，导致实际系数是 23bit 标定值；`SpeedUnit` 会 32bit 溢出，速度完全不正常。
   - 修复：顶层增加 `SpeedSclEff = use_endat3 ? 32'd3840 : SpeedScl`，不改变 AbsEncoder 的 MCU 下发值。

2. **请求 0x09 导致整帧超过 62.5µs**
   - `0x09` 返回额外 LPF 数据，整帧过长，下一个 16kHz start 到来时 PHY 仍 busy，产生 `o_status[4]` Strobe error。
   - 看门狗原为 `0xFFFF`（655µs），异常帧会卡约 10 个控制周期。
   - 修复：请求改为 `0x0C`；看门狗改为 `4000`（40µs @100MHz），仍小于 62.5µs。

3. **100MHz PHY 采样分辨率不足（最终剩余 PHY error 的主因）**
   - Manchester 短/长解码器用 `clk_rxtx` 数脉冲宽度；`clkdiv=8`、`clk_rxtx=100MHz` 时短脉冲约 7 个采样点、长脉冲约 11 个，ns 级边沿抖动容易让判决落到窗口边缘，偶发 `dec_fail`，整帧被丢弃 → 该拍 `DeltaData=0`，下一拍补成 2 倍 → 大幅尖峰。
   - 试验证明：
     - 放宽 `cfg_dec_*` 窗口无改善；
     - 降低波特率（100MHz/12 = 8.33MHz）直接无法通信，说明编码器波特率固定为 **12.5MHz**；
     - 接收端 2-of-3 滤波会拖慢 HPF，触发看门狗。
   - 最终修复：**保持波特率 12.5MHz，把 PHY 采样时钟翻倍**：
     - EnDat3 PLL 参考输入改为 50MHz `ClkIn`；
     - `clk_sys = 50 × 12 / 6 = 100MHz`；
     - `clk_rxtx = 50 × 12 / 3 = 200MHz`；
     - `cfg_clkdiv = 16`，`clk_rxtx / cfg_clkdiv = 12.5MHz`（编码器波特率不变）；
     - `cfg_dec_0..3 = 10/18/19/27`（短约 15 点、长约 23 点，余量翻倍）。
   - 这样既不改变编码器波特率，又让同样的 ns 级抖动占更少的判决窗口比例，PHY error 消失。

4. **FIFO 连续读导致采样错位**
   - 原 `rdreq = !rdempty` 会连续 pop；show-ahead FIFO 的 empty 有 CDC 延迟，`fifo_data_out_r` 在 valid 期间可能推进到下一个（旧）条目。
   - `EncDeltaCalu` 的 `CrcDoneEdge` 比 `valid` 晚一拍，可能采到旧位置/旧 `crc_err`。
   - 修复：每帧只读一次（写侧 toggle 同步 + `rd_pending && !rdempty` 门控），并把 `fifo_data_out_r` 保持到下一帧。

### 8.3 最终参数

| 项目 | 最终值 |
|---|---|
| EnDat3 PLL 参考输入 | 50MHz `ClkIn` |
| `clk_sys` | 100MHz |
| `clk_rxtx` | 200MHz |
| 编码器波特率 | 12.5MHz |
| `i_cfg_clkdiv` | 16 |
| `i_cfg_dec_0..3` | 10 / 18 / 19 / 27 |
| `i_cfg_wd_timeout` | 4000（40µs @100MHz） |
| 请求码 | `0x0C` |
| 位置 | `endat3_hpf_st[31:0]`，`ENCRES=32` |
| EnDat3 `SpeedScl` | 3840 |
| EnDat3 `PosSpdCoef` | `PosSpdCoef >> 9` |
| FIFO | 143bit，每帧单次读 + 数据保持 |

时钟结构：

```
ClkIn 50MHz
 └─ clock_reset（e3_master_pll 50MHz 输入）
      ├─ clk_sys  100MHz -> FSM / byte2frame / 解析 / FIFO 写侧
      └─ clk_rxtx 200MHz -> Manchester PHY

Clk 120MHz（主 PLL）
 └─ 仅用于 e3_master_basic_top 的 start 边沿检测
```

### 8.4 验证方法

SignalTap 观察：

1. `o_status[4:1]`：bit1 CRC、bit2 PHY、bit3 WD、bit4 Strobe，正常应全 0（bit0 idle 允许翻转）。
2. `o_rsp_frame_wr`：应每个 `SpdStartPulse`（62.5µs）正好一个；若出现 125µs 或缺失，说明帧超时/丢帧。
3. `DeltaData`（32bit 位置、16kHz）：
   - 恒速 `n` rpm 时约为 `4473.9 × n`；
   - 静止时应为 0；
   - 不应出现 0 与 2 倍交替。
4. `SpeedActual`：应约为 `10000 × n`（单位 0.0001rpm）。
5. Quartus 时序：确认 `clk_rxtx` 200MHz、`clk_sys` 100MHz 均收敛且有余量。

### 8.5 极对数/电角度说明

- `EncDeltaCalu` 的 `MecAng = AbsAngle[31:16]`（N=32）是 16bit 整圈机械角，位提取正确。
- `ElecAngCalc` 中电角度循环次数 = `ElecAngScl / 512`；默认 `ElecAngScl=2560` 对应 **5 对极**，`2048` 对应 4 对极。
- 若标称 5 对极、实测 4 个电周期/圈，优先检查：
  1. MCU 是否通过寄存器 `0x005` 写入 `ElecAngScl=2048`；
  2. `MecAng` 在一整圈内是否覆盖 0~65535；
  3. 电机实际极对数（或 `ElecAngScl` 参数）是否与标称一致。
- `MecAng` 代码本身一般无需修改。

### 8.6 注意事项

1. `e3_master_pll.vhd` 是 Quartus megafunction 文件；若用向导重新生成，必须保留 50MHz 输入、100MHz/200MHz 输出配置。
2. 200MHz `clk_rxtx` 对 Cyclone 10 LP 较激进，需关注时序余量；若不足，可考虑 150MHz + `cfg_clkdiv=12`（波特率仍 12.5MHz）作为折中。
3. EnDat3 位置模式：`PosRef`（MCU 位置指令）目前仍是 23bit 单位；若要在 EnDat3 下跑位置模式，需把 `PosRef` 按 ×512 处理，或在 MCU 侧改成 32bit 单位。
4. `WriteReg1.v` 的 `SpeedScl` 默认值保持 1966080，不再改它；EnDat3 的 3840 只由顶层 `SpeedSclEff` 强制，避免影响 AbsEncoder。
5. HEIDENHAIN master VHDL IP 未修改；本次只改了 Quartus PLL 配置文件 `e3_master_pll.vhd` 和自写 Verilog 封装。

---

## 9. 最终时钟与数据流框图

### 9.1 时钟域

```text
ClkIn 50MHz
 │
 ├──────────────► Pll (core/Pll.v)
 │                   └─ Clk 120MHz
 │                        ├─ 系统/控制环/TmSqenTop
 │                        ├─ EncoderSwitch FIFO 读侧 (i_clk_120m)
 │                        └─ EncDeltaCalu / SpeedCalc / 速度环
 │
 └──────────────► clock_reset (e3_master_pll.vhd, 50MHz 输入)
                     ├─ clk_sys  100MHz
                     │    ├─ e3_master FSM
                     │    ├─ e3_byte2frame
                     │    ├─ e3_rsp_parser_32
                     │    └─ EncoderSwitch FIFO 写侧 (clk_endat3)
                     └─ clk_rxtx 200MHz
                          └─ Manchester PHY (e3_rs485_phy)
```

| 时钟 | 频率 | 用途 |
|---|---|---|
| `ClkIn` | 50MHz | 主 PLL + EnDat3 PLL 参考 |
| `Clk` | 120MHz | 系统/控制环、速度计算、FIFO 读侧 |
| `clk_sys` | 100MHz | EnDat3 FSM/解析/FIFO 写侧 |
| `clk_rxtx` | 200MHz | EnDat3 Manchester PHY |
| `SpdStartPulse` | 16kHz | 速度采样（`CtrlPeriod=7499 @120MHz`） |

### 9.2 启动与收发路径

```text
CtrlLoopGen (CtrlPeriod=7499 @120MHz)
 └─ Sync_Pulse (16kHz)
      ├─ DelayCounter==1024 ─► AbsStartPulse ─► e3_master_basic_top
      │                                           │
      │                                           ├─ start 边沿/toggle (clk 120MHz)
      │                                           └─ sync 到 clk_rxtx(200MHz)
      │                                                └─ e3_master PHY start
      │
      └─ DelayCounter==7300 ─► SpdStartPulse (速度采样)

Endat3Rx ─► PHY(clk_rxtx 200MHz, Manchester 短/长解码)
              └─ byte ──CDC──► e3_byte2frame(clk_sys 100MHz)
                                 └─ e3_rsp_parser_32(clk_sys)
                                      ├─ endat3_hpf_st[31:0]
                                      ├─ o_rsp_frame_wr
                                      └─ hpf_crc_error
```

### 9.3 位置/速度数据流

```text
e3_rsp_parser_32
  endat3_hpf_st[31:0] / frame_wr / crc_err
        │
        ▼
EncoderSwitch
  143bit async FIFO: wrclk=100MHz, rdclk=120MHz
  每帧单次读 (toggle + pending + !empty)，数据保持到下一帧
        │
        ▼
EncoderTop.o_position = 32bit 位置
        │
        ▼
EncDeltaCalu #(ENCRES=32) @120MHz
  SpdStartPulse 采样 AbsAngle
        ├─ MecAng[15:0] ──► ElecAngCalc(ElecAngScl) ──► 电角度/换相
        ├─ DeltaPos / DeltaEnc
        └─ DeltaData(AbsIncr)
                │
                ▼
SpeedCalc
  EnDat3 : SpeedSclEff = 3840
  Abs    : SpeedScl (MCU 下发)
                │
                ▼
SpeedActual ──► SpdBqLpfCalc ──► SpeedActualLpF ──► SpdRegu / 速度环
```

### 9.4 关键时序关系

```text
|<------------------- 62.5us (16kHz) ------------------->|
Sync_Pulse
  |-- 1024 clk (8.5us) --> AbsStartPulse
  |                             |<---- EnDat3 request + HPF/LPH/LPF ---->
  |-- 7300 clk (60.8us) ------------------------------> SpdStartPulse
                                                              |
                                                              +--> DeltaDonePulse
                                                                   +--> SpeedDonePulse
                                                                        +--> SpdLpfDone
```

- `clk_rxtx / cfg_clkdiv = 200MHz / 16 = 12.5MHz`，编码器波特率不变。
- `cfg_dec_0..3 = 10/18/19/27`：短脉冲约 15 个 200MHz 采样点，长脉冲约 23 个，判决余量为 100MHz 方案的两倍。
- `cfg_wd_timeout = 4000`（40µs @100MHz），异常帧最多卡 40µs，仍小于 62.5µs 控制周期。

---

## 10. 调试观测变量表

> 采样时钟建议：系统/速度链路用 `Clk`（120MHz）；EnDat3 PHY 用 `clk_rxtx`（200MHz）；协议/解析用 `clk_sys`（100MHz）。
> 下表中的“正常/预期”均针对最终配置：`clk_rxtx=200MHz`、`cfg_clkdiv=16`、请求 `0x0C`、32bit 位置、16kHz 速度采样。

### 10.1 EnDat3 通信状态（最先看）

| 信号 | 位宽/时钟域 | 正常/预期 | 异常判断与用途 |
|---|---|---|---|
| `o_status[0]` | 1bit / `clk_sys` | 帧间隙为 1（idle） | 长时间为 0 表示 master 卡在收发状态 |
| `o_status[1]` | 1bit / `clk_sys` | 0 | 1 = CRC 错误（帧数据被丢弃） |
| `o_status[2]` | 1bit / `clk_sys` | 0 | 1 = PHY 错误（Manchester/字节解码失败；本次尖峰主因） |
| `o_status[3]` | 1bit / `clk_sys` | 0 | 1 = Watchdog 错误（HPF 未在 `cfg_wd_timeout` 内完成） |
| `o_status[4]` | 1bit / `clk_sys` | 0 | 1 = Strobe 错误（上一帧未收完，下一个 start 被拒绝） |
| `o_rsp_frame_wr` | 1bit 脉冲 / `clk_sys` | 每 62.5µs 一个脉冲 | 缺失/周期变 125µs → 丢帧、帧超时或 PHY 错 |
| `o_hpf` | 1bit / `clk_sys` | 每个响应帧开始阶段为 1 | 观察 HPF 持续时间；过长会挤占 LPF/下一帧 |
| `o_lph` / `o_lpf` | 1bit / `clk_sys` | 紧随 HPF 后依次为 1 | 判断当前收到哪一段；LPF 个数异常说明请求码不对 |
| `o_hpf_crc_error` | 1bit / `clk_sys` | 0 | 1 = HPF CRC 失败；位置不会更新 |
| `o_lph_crc_error` / `o_lpf_crc_error` | 1bit / `clk_sys` | 0 | LPH/LPF CRC 失败（当前 `endat3_crc_err` 只取 HPF） |
| `o_hpf_st[31:0]` | 32bit / `clk_sys` | 旋转时单调变化；静止时稳定 | 若本身跳变/回绕异常 → 主站/编码器数据问题，不是后级速度算法 |
| `o_hpf_mt[15:0]` | 16bit / `clk_sys` | 单圈编码器为 0 | 多圈编码器可用来核对圈数 |
| `o_hpf_status[7:0]` | 8bit / `clk_sys` | 编码器状态 | 结合编码器手册判断报警/警告 |
| `o_lph_status[7:0]` / `o_lph_nlpf[7:0]` | 8bit / `clk_sys` | 状态/LPF 个数 | LPF 个数异常大 → 整帧过长，易触发 strobe |

### 10.2 时钟、启动与物理层

| 信号 | 位宽/时钟域 | 正常/预期 | 异常判断与用途 |
|---|---|---|---|
| `ClkIn` | 50MHz | 稳定 50MHz | 主 PLL 与 EnDat3 PLL 的共同参考 |
| `Clk` | 120MHz | 稳定 120MHz | 系统/控制环/速度计算 |
| `clk_sys` | 100MHz | 稳定 100MHz | EnDat3 FSM/解析/FIFO 写侧；PLL 未锁定则无时钟 |
| `clk_rxtx` | 200MHz | 稳定 200MHz | Manchester PHY；Fmax 必须收敛 |
| `Sync_Pulse` | 1bit 脉冲 / 120MHz | 16kHz（62.5µs） | 控制周期基准；异常会导致采样节拍错 |
| `AbsStartPulse` | 1bit 脉冲 / 120MHz | `DelayCounter=1024`（约 8.5µs） | EnDat3 帧启动；缺失 → 没有新位置 |
| `SpdStartPulse` | 1bit 脉冲 / 120MHz | `DelayCounter=7300`（约 60.8µs） | 速度采样点；与帧完成时刻的余量决定是否丢帧 |
| `i_start` | 1bit / 120MHz | 与 `AbsStartPulse` 同源 | 观察 master 是否每周期都收到 start |
| `o_sdout` / `o_soen` | 1bit / `clk_rxtx` | 请求期间有串行波形/使能 | 判断请求是否真正发出、总线方向切换是否正常 |
| `o_test[2]`（`sdin_sync`） | 1bit / `clk_rxtx` | 干净短/长脉冲 | 用 **200MHz（`clk_rxtx`）** 采集量脉宽：短约 15 点、长约 23 点（<10 或 >27 说明边沿/干扰）；若用 120MHz 采集则约 9/14 点 |
| `o_test[3]`（`pre_detect`） | 1bit / `clk_sys` | 响应前导码检测 | 不出现 → 前导码/接线/极性异常 |
| `o_runtime[15:0]` / `o_runtime_wr` | 16bit / `clk_sys` | 有更新 | 用于测量响应时间/看门狗余量 |
| `Endat3Rx` / `i_rxd` | 1bit | 空闲电平稳定，收发时干净 | 示波器重点看振铃、过冲、上升沿、共模干扰 |

### 10.3 位置与 FIFO 链路

| 信号 | 位宽/时钟域 | 正常/预期 | 异常判断与用途 |
|---|---|---|---|
| `EncoderTop.o_position`（`EncData23`） | 32bit / 120MHz | 旋转时单调变化 | 后级位置/速度的总输入 |
| `fifo_data_out_valid` | 1bit 脉冲 / 120MHz | 每帧一个单周期脉冲 | 多脉冲 → FIFO 读逻辑异常；缺失 → 帧没写入/没读到 |
| `fifo_data_out_r[77:46]` | 32bit / 120MHz | 两次 valid 之间保持不变 | 若在 valid 之间变化 → 读侧仍在推进旧条目 |
| `buf_fifo_empty` / `buf_fifo_full` | 1bit / 120MHz | empty 大部分时间为 1；full 恒 0 | full=1 表示读侧没跟上（不应出现） |
| `rd_pending` / `fifo_rd_req` | 1bit / 120MHz | 每帧各出现一次 | pending 长期为 1 → FIFO 没有新数据/写侧异常 |
| `AbsAngle[31:0]` | 32bit / 120MHz | 等于最近一次有效位置 | 与 `o_hpf_st`/FIFO 位置对比，判断是否采到旧值 |
| `MecAng[15:0]` | 16bit / 120MHz | 一整圈覆盖 0~65535 | 检查机械角是否满量程（极对数/换相问题） |
| `EncDonePulse` | 1bit 脉冲 / 120MHz | 每帧一个 | 与 `fifo_data_out_valid` 对应 |
| `CrcDone` / `CrcErr` | 1bit / 120MHz | CrcDone 每帧一个；CrcErr 正常 0 | CrcErr 异常会触发 `AbsAngle` 外推 |
| `DeltaEnc[31:0]` / `DeltaPos[31:0]` | 32bit / 120MHz | 旋转时为正/负的连续值 | 判断位置增量方向和大小 |

### 10.4 速度计算链路

| 信号 | 位宽/时钟域 | 正常/预期 | 异常判断与用途 |
|---|---|---|---|
| `DeltaData` / `AbsIncr[31:0]` | 32bit / 120MHz | 恒速 `n` rpm 时约 `4473.9 × n`（32bit/16kHz）；静止为 0 | **核心观测量**：出现 0 或 2 倍交替 → 丢帧/采样错位；持续偏大/偏小 → 系数/位置缩放错 |
| `EncDeltaCalu.DonePulse`（`DeltaDonePulse`） | 1bit 脉冲 / 120MHz | 每 62.5µs 一个 | 速度计算是否每周期启动 |
| `SpeedSclEff` | 32bit / 120MHz | EnDat3 = `0x00000F00`（3840） | 若不是 3840 → 顶层 mux 或 MCU 覆盖问题 |
| `SpeedScl`（MCU） | 32bit / 120MHz | AbsEncoder 用 1966080 | 仅用于 AbsEncoder；EnDat3 不应使用它 |
| `SpeedUnit[31:0]` | 32bit / 120MHz | 恒速 `n` 时约 `268435 × n` | 溢出/回绕 → `SpeedScl` 与位置位宽不匹配 |
| `SpeedUnit[31:16]` | 16bit / 120MHz | 与转速成正比 | 用于 `MotorSpeed`/解耦前馈 |
| `SpeedActual`（`SpeedActualFilter`） | 32bit / 120MHz | 约 `10000 × n`（单位 0.0001rpm） | 若 `SpeedUnit` 正常但此值异常 → 后级乘法/移位问题 |
| `SpeedActualLpF` | 32bit / 120MHz | 滤波后的速度，用于速度环 | 观察毛刺是否在滤波后仍存在 |
| `SpeedDonePulse` / `SpdLpfDone` | 1bit 脉冲 / 120MHz | 每周期各一个 | 缺失 → 速度环时序/`TmSqenCtrl` 异常 |
| `SpdStartPulse` | 1bit 脉冲 / 120MHz | 每 62.5µs 一个 | 与 `o_rsp_frame_wr` 对照，判断位置更新是否落在采样窗口内 |

### 10.5 电角度/极对数

| 信号 | 位宽/时钟域 | 正常/预期 | 异常判断与用途 |
|---|---|---|---|
| `ElecAngScl[15:0]` | 16bit / 120MHz | 5 对极 = 2560；4 对极 = 2048 | 读回寄存器 0x005 或 SignalTap；实测 4 个电周期/圈时优先查这里 |
| `ElecAng[14:0]` | 15bit / 120MHz | 每机械圈循环 `ElecAngScl/512` 次 | 观察每圈循环次数，确认极对数 |
| `CompAng[14:0]` | 15bit / 120MHz | 与 `ElecAng` 相近（带补偿） | 相位补偿异常会导致换相/转矩问题 |
| `MecAng[15:0]` | 16bit / 120MHz | 0~65535 / 机械圈 | 不满量程 → 位置缩放/位提取问题 |
| `EncResMode` | 3bit | 固定 `3'd1` | 当前 `EncDeltaCalu` 硬编码；修改时注意 `MecAng` case |

### 10.6 推荐的最小 SignalTap 集合

若只能加少量探针，建议优先：

1. `o_status[4:0]`、`o_rsp_frame_wr`、`o_hpf`
2. `EncDeltaCalu.DeltaData[31:0]`、`DeltaDonePulse`
3. `SpeedSclEff`、`SpeedUnit[31:0]`、`SpeedActual`
4. `fifo_data_out_valid`、`fifo_data_out_r[77:46]`、`buf_fifo_empty`
5. `AbsStartPulse`、`SpdStartPulse`、`Sync_Pulse`
6. `ElecAngScl`、`MecAng`、`ElecAng`
7. `o_test[2]`（需要看物理层脉宽时）

这组信号可以覆盖“通信 → 帧/位置 → FIFO → 速度 → 电角度”整条链路，定位问题时先看 `o_status` 和 `DeltaData` 即可快速区分是通信丢帧还是后级计算问题。

---

## 11. 速度换算系数计算

### 11.1 计算目标

`SpeedCalc` 输出的 `SpeedActual` 单位是 **0.0001 rpm**：

```
SpeedActual = n × 10000        // n 为实际转速，单位 rpm
```

例如 100rpm 对应 `1,000,000`。

### 11.2 符号说明

| 符号 | 含义 | 当前值 |
|---|---|---|
| `CPR` | 编码器每圈位置计数 | 23bit：2^23 = 8,388,608；EnDat3 32bit：2^32 = 4,294,967,296 |
| `fs` | 速度采样频率 | 16kHz（`CtrlPeriod=7499` @120MHz） |
| `nmax` | 设计最大转速 | 8000 rpm |
| `DeltaData` | 相邻两次速度采样的位置增量 | 由 `EncDeltaCalu` 输出 |
| `n` | 实际转速 | rpm |

### 11.3 `DeltaData` 与转速的关系

转速 `n` rpm 对应：

```
每秒机械转数 = n / 60
每个速度采样周期的转数 = (n / 60) / fs
每周期位置增量 = CPR × (n / 60) / fs
```

即：

```
DeltaData = CPR × n / (60 × fs)
```

### 11.4 `SpeedCalc` 内部定点运算

`SpeedCalc.v` 使用两级定点乘法：

```verilog
// 第一级：保留 6bit 小数
SpeedUnit = (SpeedScl × DeltaData) >> 6;      // N_UNITQ = 6

// 第二级：归一化到 0.0001rpm
SpeedActual = (SpeedUnit × 80000000) >> 31;   // N_ACTUALQ = 31
```

合并：

```
SpeedActual = SpeedScl × DeltaData × 80,000,000 / (2^6 × 2^31)
```

其中：

```
MAXSPEED = 80,000,000 = 8000 rpm × 10000
```

它对应 `SpeedUnit` 的满量程 `2^31`。

### 11.5 推导 `SpeedScl`

把 `DeltaData = CPR × n / (60 × fs)` 代入：

```
SpeedActual = SpeedScl × CPR × n × 80,000,000
              / (60 × fs × 2^6 × 2^31)
```

令其等于 `n × 10000`：

```
SpeedScl = 10000 × 60 × fs × 2^6 × 2^31 / (CPR × 80,000,000)
```

又因为 `80,000,000 = 8000 × 10000`，消掉 10000：

```
SpeedScl = 2^31 × 60 × fs × 2^6 / (CPR × 8000)
```

这就是 `SpeedCalc.v` 注释中的公式：

```
SpeedScl = 2^31 × 60 × 速度采样频率 × 2^6 / (CPR × NMAX)   NMAX = 8000
```

### 11.6 具体数值

**23bit AbsEncoder：**

```
CPR = 2^23
fs  = 16000
nmax = 8000

SpeedScl = 2^31 × 60 × 16000 × 64 / (2^23 × 8000)
         = 1,966,080
```

**EnDat3 32bit：**

```
CPR = 2^32

SpeedScl = 1,966,080 / 2^(32-23)
         = 1,966,080 / 512
         = 3,840
```

两种位置的系数关系：

```
SpeedScl(32bit) = SpeedScl(23bit) / 512
```

### 11.7 实现位置

`PmsmCtrlTop_Mars.v` 中按协议选择：

```verilog
SpeedSclEff = use_endat3 ? 32'd3840 : SpeedScl;
```

- AbsEncoder：继续使用 MCU 下发的 `SpeedScl`（默认 1966080）；
- EnDat3：强制 `3840`。

注意：`WriteReg1.v` 的默认值仍是 `1966080`，且 MCU 可以通过 `0x007/0x008` 改写 `SpdSclTmp`；`SpeedScl` 每个 `Sync` 都会从 `SpdSclTmp` 重装。因此只在 `WriteReg1.v` 改默认值可能被 MCU 覆盖，最终应由顶层 `SpeedSclEff` 做协议相关覆盖。

### 11.8 验算：100rpm / 32bit

```
DeltaData   = 2^32 × 100 / (60 × 16000) ≈ 447,392
SpeedUnit   = 3840 × 447,392 / 64        ≈ 26,843,520
SpeedActual = 26,843,520 × 80,000,000 / 2^31
            ≈ 1,000,000
```

`1,000,000` 对应 `100.0000 rpm`，与目标一致。

### 11.9 易错点

1. **`fs` 是速度采样频率，不是 PWM 频率**：当前由 `CtrlPeriod=7499 @120MHz` 得到 16kHz；改控制周期要按比例改 `SpeedScl`。
2. **`nmax` 与 `MAXSPEED` 必须匹配**：`MAXSPEED=80,000,000` 对应 8000rpm；改最大转速时两者都要改。
3. **`SpdDivEn`**：`SystemCtrl[11]=1` 时 `EncDeltaCalu` 会把位置增量按 `/16` 处理（`AbsAngle[N-1:4]`），等效 `DeltaData` 小 16 倍；默认应为 0。
4. **位置位宽必须与 `CPR` 一致**：32bit 位置配 3840，23bit 位置配 1966080，不能混用。
5. **32bit `SpeedUnit` 溢出**：`nmax=8000` 时 `SpeedUnit` 最大约 `2^31`，是安全的；若误用 1966080 配 32bit 位置，`SpeedUnit` 会 32bit 溢出，速度会变成乱数而不是简单偏大。

---

## 12. EnDat3 看门狗（`i_cfg_wd_timeout`）设置规则

> 本节按当前最终配置计算：`ENCRES=23`、`clk_rxtx=150MHz`、`cfg_clkdiv=12`、`clk_sys=100MHz`、EnDat3 波特率 12.5MHz。
> 若 `clk_sys` 或波特率改变，按 12.5、12.6 的公式重新换算。
>
> 注：第 8~11 节中的 `clk_rxtx=200MHz / 32bit / SpeedScl=3840` 是早期方案；当前最终配置为 **23bit + 150MHz + 1966080**，本节按当前配置计算。

### 12.1 计数单位与公式

`i_cfg_wd_timeout` 是 **`clk_sys` 域的周期数**，不是微秒：

```text
t_wd ≈ (i_cfg_wd_timeout + 1~2) / f_clk_sys
```

对应实现：

- `e3_watchdog.vhd`：`s_counter <= cfg_wd_timeout`，每个 `clk_sys` 上升沿减 1；
- 减到 0 时输出 `wd_error`，同时 `clear_int` 让 FSM 中止当前接收；
- `o_status[3]` 记录该错误。

### 12.2 计时窗口（只覆盖响应起始 + HPF）

`e3_master_fsm.vhd` 中：

| FSM 状态 / 事件 | `wd_active` | 说明 |
|---|---|---|
| `C_FSM_CHG2RXD`，`tx_idle=1` | 置 1 | 请求发送完成，开始等待响应 |
| `C_FSM_RCV_HPF` 收完 `C_BYTES_HPF` | 清 0 | HPF 接收完成，watchdog 停止 |
| `C_FSM_TX_ABORT` / `C_FSM_RX_ABORT` | 清 0 | 中止时停止 |

因此：

```text
watchdog 窗口 = 响应延迟 + 前导码 + HPF 接收时间
```

**不包括 LPH/LPF，也不包括整个 62.5µs 帧。**

### 12.3 取值上下限

#### 下限：不能误报

```text
t_wd > t_rsp_delay_max + t_HPF_max + margin
```

当前 12.5MHz 波特率下的估算：

| 项目 | 时间 |
|---|---:|
| 请求 4 字节（在 watchdog 启动前） | ≈ 3~4µs |
| 响应延迟 + 前导码 | ≈ 1~2µs |
| HPF 8 字节（按 9~10bit/字节） | ≈ 5.8~6.4µs |
| watchdog 实际需要覆盖 | **≈ 8~10µs** |

所以低于约 10µs 就有误报风险。

#### 上限：不能阻塞下一帧

```text
t_req + t_wd + abort 时间 < T_frame
```

当前：

- `T_frame = 62.5µs`（16kHz 控制周期）；
- `t_req ≈ 3~4µs`；
- 所以 `t_wd` 上限约 **57~59µs**。

超过上限时，响应丢失会让 master 一直处于 busy，下一帧 start 被拒绝，表现为：

- `o_status[3] = 1`（watchdog）；
- 随后 `o_status[4] = 1`（strobe error）；
- 速度采样变 0。

之前的 `0xFFFF`（655µs）就是超过上限的典型。

### 12.4 当前值核算

当前 `EncoderTop.v`：

```verilog
.i_cfg_wd_timeout(16'd4000),   // 40us @100MHz
```

```text
4000 / 100MHz = 40µs
```

- 实际需要 ≈ 8~10µs；
- 上限 ≈ 57~59µs；
- 40µs 位于中间，余量约 4~5 倍；
- 与 16kHz 帧周期兼容。

**结论：当前 4000 @100MHz 是安全值，可以保持。**

### 12.5 换 `clk_sys` 时的换算

保持同样的 40µs：

| `f_clk_sys` | `i_cfg_wd_timeout` | 实际时间 |
|---:|---:|---:|
| 50MHz | 2000 | 40µs |
| 100MHz | 4000 | 40µs |
| 150MHz | 6000 | 40µs |
| 200MHz | 8000 | 40µs |

公式：

```text
i_cfg_wd_timeout = t_wd(µs) × f_clk_sys(MHz)
```

**特别注意：** 如果 `clk_sys` 切到 50MHz 但仍保留 4000，实际超时变成 80µs，超过 62.5µs 帧周期，之前的丢帧/strobe error 会重新出现。必须同步改成 2000。

### 12.6 换波特率时的换算

HPF 时间是 8 字节：

```text
t_HPF ≈ 8 × (9~10bit) / f_baud
```

| 波特率 | HPF 时间 | 建议 `t_wd`（100MHz） |
|---:|---:|---:|
| 12.5MHz | ≈ 5.8~6.4µs | 4000（40µs） |
| 12MHz | ≈ 6.0~6.7µs | 4000 |
| 10MHz | ≈ 7.2~8.0µs | 4000 |

只要 `t_wd` 仍大于 `t_rsp_delay + t_HPF` 且小于帧周期，4000 都可以沿用；如果降到 5MHz 以下，需要重新核算。

### 12.7 注意事项

1. **`0` 不是关闭 watchdog**，而是立即超时。要关闭只能：
   - `G_IMPL_WATCHDOG = 0`，或
   - `i_enable = 0`。
2. 计数器 16bit，最大 65535：
   - 100MHz 下理论最大 655µs；
   - 但实际可用上限受 62.5µs 帧周期限制，不要使用接近 65535 的值。
3. 如果使能了 bus response（`i_en_bus_rsp=1`），第二段 HPF 会再次启动 watchdog，窗口规则相同。
4. watchdog 只覆盖 HPF；LPH/LPF 丢失由 FSM/上层帧超时处理，不要指望加大 `i_cfg_wd_timeout` 来解决 LPF 丢失。
5. 请求码决定整帧长度，但不改变 watchdog 的 HPF 窗口；整帧长度仍需 < 62.5µs，否则会触发 strobe error。

### 12.8 调试方法

| 观测 | 说明 |
|---|---|
| `o_status[3]` | 1 = watchdog 超时；先确认响应是否真的没来 |
| `o_hpf` | 看 HPF 持续时间和是否正常拉低 |
| `o_runtime[15:0]` / `o_runtime_wr` | 测量实际响应时间，核对 watchdog 余量 |
| `o_test[3]`（`pre_detect`） | 前导码是否检测到；不出现说明响应没来/极性错 |
| `o_status[2]` | PHY 错误也会导致响应收不到，先排除 PHY |