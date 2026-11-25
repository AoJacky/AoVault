# EnDat3 异步时钟设计

## 1. 模块职责

`EncoderSwitch` 负责双编码器协议多路选择 + 跨时钟域（CDC）处理。

输入接口包括两组协议接口：

- SmartABS 数据流；
- EnDat3 数据流；
- 协议切换信号 `i_use_endat3`。

输出接口适配协议解码模块统一格式。

其中：

- SmartABS 数据流工作在系统时钟 **120MHz**，通过 `i_use_endat3` 控制，直接通向输出接口；
- EnDat3 数据流工作在 **100MHz** 时钟域（`clk_sys`），需要经过跨时钟处理后同步到 **120MHz** 输出侧，这里使用双端口 FIFO IP 进行跨时钟处理。

![](https://odin-confluence.abb.com/download/attachments/948756901/image-2026-11-2_10-13-21.png?version=1&modificationDate=1793585601790&api=v2 "Servo SW > EnDat 3 Asynchronous Clock Designs > image-2026-11-2_10-13-21.png")

## 2. 当前时钟方案

### 2.1 板级输入

| 时钟      |    频率 | 说明                            |
| ------- | ----: | ----------------------------- |
| `ClkIn` | 50MHz | 板级晶振，主 PLL 与 EnDat3 PLL 的共同参考 |

### 2.2 主 PLL

| 输出         |     频率 | 用途                       |
| ---------- | -----: | ------------------------ |
| c0 `Clk`   | 120MHz | 系统控制、FOC、速度/位置计算、FIFO 读侧 |
| c1 `Clk1M` |   5MHz | PLnBlock 慢速采样            |
| c2         |   1MHz | 未使用                      |
| c3 `Clk3X` | 360MHz | MCU 并口输入滤波               |

### 2.3 EnDat3 PLL

EnDat3 PLL 直接使用 **50MHz `ClkIn`** 作为输入，不使用 120MHz 系统 PLL，避免 PLL 到 PLL 的抖动累积。

| 输出            |         频率 | 用途                                   |
| ------------- | ---------: | ------------------------------------ |
| c0 `clk_sys`  | **100MHz** | EnDat3 FSM、byte2frame、parser、FIFO 写侧 |
| c1 `clk_rxtx` | **200MHz** | Manchester PHY 采样/收发                 |

### 2.4 EnDat3 参数

| 参数               |         当前值 | 关系                        |
| ---------------- | ----------: | ------------------------- |
| `clk_rxtx`       |      200MHz | PHY 采样时钟                  |
| `cfg_clkdiv`     |      **16** | `200 / 16 = 12.5MHz`      |
| EnDat3 波特率       | **12.5MHz** | 编码器固定速率                   |
| `cfg_dec_0`      |           9 | short 下限（官方值）            |
| `cfg_dec_1`      |          18 | short 上限（官方值）            |
| `cfg_dec_2`      |          19 | long 下限（官方值）             |
| `cfg_dec_3`      |          26 | long 上限（官方值）             |
| `cfg_wd_timeout` |        4000 | `4000 / 100MHz = 40µs`    |
| 请求码              |      `0x09` | 24bit `{16'h0000, 8'h09}` |

解码器计数关系：

```text
short 期望计数 ≈ cfg_clkdiv     = 16
long  期望计数 ≈ 1.5*cfg_clkdiv = 24
```

当前阈值 `9..18 / 19..26` 覆盖 16 和 24（官方 200MHz/12.5Mbps 推荐值）。

## 3. 时钟域划分

| 时钟域          |     频率 | 主要逻辑                                                    |
| ------------ | -----: | ------------------------------------------------------- |
| 系统域          | 120MHz | `EncoderSwitch` 读侧、`EncDeltaCalu`、`SpeedCalc`、控制环       |
| EnDat3 系统域   | 100MHz | `e3_master` FSM、`e3_byte2frame`、`e3_rsp_parser`、FIFO 写侧 |
| EnDat3 PHY 域 | 200MHz | `e3_rs485_phy`、Manchester 短/长解码、TX/RX 移位                |

### 3.1 跨时钟域路径

| 路径             | 方向                              | 处理方式                                                                                                                                                                                        |
| -------------- | ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 启动脉冲           | 120MHz → 200MHz                 | `clk` 域把 `i_start` 上升沿转成 toggle，`e3_sync_bit(G_LEN=2)` 2FF 同步到 `clk_rxtx`，再与延迟一拍异或，还原单周期 `start` 脉冲                                                                                         |
| PHY 状态/数据      | 200MHz → 100MHz                 | `e3_phy_sync2sys`：`rx_status` / `tx_idle` / `strobe_error` 用 2FF；`rx_wr` 用 `e3_sync_pulse`（latch + 2FF + ack）；`rx_data` 在 `clk_sys` 域用同步后的 `rx_wr` 采样（源端保持数据）；`start_sys` 由 `tx_idle` 下降沿产生 |
| 编码器帧数据         | 100MHz → 120MHz                 | 138bit 双时钟异步 FIFO（写 `clk_sys` 100MHz，读 `Clk` 120MHz），每帧单次读 + 数据保持                                                                                                                           |
| 编码器错误 (CRC/超时/帧错误) | 100MHz → 120MHz      | `EncoderSwitch` 的 `endat3_error_sync1/sync2` 2FF 同步（不进 FIFO，避免错误帧不写 FIFO 导致错误被吞掉）                                                                                                     |
| `i_use_endat3` | 120MHz → 100MHz；120MHz → 120MHz | 120→100MHz 2FF 同步后用于**写侧使能** `wr_pulse`；120→120MHz 2FF 仅用于**读侧使能/时序对齐**（不是真正的 CDC）；FIFO `aclr` 使用**原始** `i_use_endat3`，由 FIFO IP 的 `read_aclr_synch` / `write_aclr_synch` 在内部同步             |
| 复位             | `nres_in` + PLL locked → 各域     | `clock_reset` 在 `clk_sys` / `clk_rxtx` 域各用 3bit 移位寄存器同步释放；`nres_in=0` 或 `locked=0` 时异步复位                                                                                                    |

## 4. 双端口 FIFO CDC

### 4.1 配置

| 项目      | 值                                              | 说明                                    |
| ------- | ---------------------------------------------- | ------------------------------------- |
| FIFO 类型 | 双时钟异步 FIFO                                     | `encoder_sw`                          |
| 数据位宽    | **138bit**                                     | 状态/地址/数据/位置/多圈等统一打包（错误位走独立 CDC 通道）    |
| 深度      | 4（`lpm_widthu=2`）                              | 每帧单次写入                                |
| 写时钟     | `clk_sys` 100MHz                               | EnDat3 系统域                            |
| 读时钟     | `Clk` 120MHz                                   | 主系统域                                  |
| 异步清零    | `aclr = !i_nReset \|\| !i_use_endat3`          | 使用**原始** `i_use_endat3`，不是 2FF 同步后的版本 |
| 清零同步    | `read_aclr_synch = ON`，`write_aclr_synch = ON` | FIFO IP 内部把异步清零同步到读/写时钟域              |

`i_use_endat3` 同时分别 2FF 同步到 100MHz 和 120MHz 域：

```verilog
use_endat3_sys_sync <= {use_endat3_sys_sync[0], i_use_endat3};  // 100MHz
use_endat3_rd_sync  <= {use_endat3_rd_sync[0],  i_use_endat3};  // 120MHz
```

同步后的 `use_endat3_sys` / `use_endat3_rd` 用于读写逻辑的同步使能；FIFO 的清零仍使用原始 `i_use_endat3`，由 FIFO IP 的 `read_aclr_synch` / `write_aclr_synch` 在内部同步。

### 4.2 读写机制

写侧：

```verilog
wr_pulse = use_endat3_sys && i_endat3_data_valid && !wr_valid_d && !buf_fifo_full;
```

即每帧只写一次，避免 `data_valid` 持续为高时重复写入。

读侧：

```verilog
fifo_rd_req = use_endat3_rd && rd_pending && !buf_fifo_empty;
```

写侧每帧翻转一次 `wr_toggle`，同步到 120MHz 后产生 `rd_toggle_pulse`，置位 `rd_pending`；读侧在 `rd_pending && !empty` 时只弹出一笔数据。

这样做的原因：

- 不能使用“非空即读”，否则 FIFO 空标志的 CDC 延迟会导致连续弹出旧条目；
- `fifo_data_out_r` 在两次帧之间保持不变；
- `EncDeltaCalu` 在 valid 后一个周期采样，必须保证数据不会提前切到下一笔。

`fifo_data_out_valid` 为 `fifo_rd_req` 在 120MHz 域延迟一个时钟输出：

```verilog
fifo_data_out_valid <= fifo_rd_req;
```

`o_enc_data_valid` 直接使用该信号，因此有效标志相对读请求延迟 **1 个 120MHz clk**。

## 5. 138bit 数据排列

FIFO 数据由高到低排列：

| 位域          | 字段                         |  宽度 |
| ----------- | -------------------------- | --: |
| `[137:122]` | `i_endat3_response_status` |  16 |
| `[121:106]` | `i_endat3_response_addr`   |  16 |
| `[105:90]`  | `i_endat3_response_data_h` |  16 |
| `[89:74]`   | `i_endat3_response_data_l` |  16 |
| `[73:42]`   | `i_endat3_position`        |  32 |
| `[41:26]`   | `i_endat3_multiturn`       |  16 |
| `[25:18]`   | `i_endat3_enc_id`          |   8 |
| `[17:10]`   | `i_endat3_almc`            |   8 |
| `[9:2]`     | `i_endat3_status_field`    |   8 |
| `[1]`       | `i_endat3_data_error`      |   1 |
| `[0]`       | `i_endat3_frame_on_fault`  |   1 |

注意：

- 错误位（CRC / 超时 / 帧错误）不经 FIFO 传递，全部走独立 CDC 通道（见第 3.1 节），FIFO 中不再保留副本；
- `o_enc_encoder_done` 和 `o_enc_crc_done` 由 `fifo_data_out_valid` 产生；
- EnDat3 位置当前取 `endat3_hpf_st`（parser 已直接截断 HPF 字 `[31:9]` 输出 23bit 单圈位置），再零扩展到 32bit 存入 `[73:42]`。

## 6. 复位与 PLL 锁定

EnDat3 时钟由 `clock_reset` 产生：

```text
clk_in  = ClkIn 50MHz
clk_sys = 100MHz
clk_rxtx = 200MHz
```

`clock_reset` 内部使用 EnDat3 PLL 的 `locked` 信号，对 `clk_sys` 和 `clk_rxtx` 分别做 3 级移位复位同步：

```text
nres_sys  = sync3(locked && nres_in, clk_sys)
nres_rxtx = sync3(locked && nres_in, clk_rxtx)
```

如果 PLL 未锁定，`nres_sys/nres_rxtx` 保持为 0，EnDat3 不会启动通信。

FIFO 的异步清零：

```verilog
aclr = !i_nReset || !i_use_endat3;
```

FIFO IP 打开 `read_aclr_synch` / `write_aclr_synch`，内部对异步清零做同步；`i_use_endat3` 另外在 100MHz/120MHz 域做 2FF 同步，用于读写逻辑的同步清空。

## 7. SDC 约束

### 7.1 时钟定义

```tcl
# 板级输入
create_clock -name {ClkIn} -period 20.000 [get_ports {ClkIn}]

# 主 PLL
create_generated_clock -name {Pll|...|clk[0]} \
  -source [get_pins {Pll|...|inclk[0]}] \
  -multiply_by 12 -divide_by 5 -master_clock {ClkIn} \
  [get_pins {Pll|...|clk[0]}]

create_generated_clock -name {Pll|...|clk[3]} \
  -source [get_pins {Pll|...|inclk[0]}] \
  -multiply_by 36 -divide_by 5 -master_clock {ClkIn} \
  [get_pins {Pll|...|clk[3]}]

# EnDat3 PLL
create_generated_clock -name {EncoderTop|...|clk[0]} \
  -source [get_pins {EncoderTop|...|inclk[0]}] \
  -multiply_by 2 -divide_by 1 -master_clock {ClkIn} \
  [get_pins {EncoderTop|...|clk[0]}]

create_generated_clock -name {EncoderTop|...|clk[1]} \
  -source [get_pins {EncoderTop|...|inclk[0]}] \
  -multiply_by 4 -divide_by 1 -master_clock {ClkIn} \
  [get_pins {EncoderTop|...|clk[1]}]
```

### 7.2 异步时钟组

```tcl
set_clock_groups -asynchronous \
  -group {ClkIn Pll|...|clk[0] Pll|...|clk[3]} \
  -group {EncoderTop|...|clk[0]} \
  -group {EncoderTop|...|clk[1]}
```

跨域路径均已使用 2FF 同步器、`e3_sync_pulse` 握手或双时钟 FIFO，因此按异步时钟组处理。

## 8. 当前时序结果

方案 A（200MHz/16，fitter seed 6）最新编译结果：

| 时钟 | Slack |
|---|---:|
| 主 PLL 120MHz | +0.337ns |
| 主 PLL 360MHz | +0.231ns |
| EnDat3 200MHz `clk_rxtx` | **+0.262ns** |
| EnDat3 100MHz `clk_sys` | +3.990ns |
| ClkIn 50MHz | +16.662ns |

TNS = 0，所有 corner 均为正。  
`SEED 6` 已写入 QSF；200MHz PHY 和 120MHz 主时钟都有正余量，但余量都不算大，后续改 RTL 需重新 STA。

## 9. 关键约束与注意事项

1. **200MHz 必须与 `cfg_clkdiv=16` 成对使用**  
   ```text
   f_baud = 200MHz / 16 = 12.5MHz
   ```
   任何一项改成 150MHz 或 12 分频，都会使实际波特率偏离 12.5MHz，通信无法建立。  
   HEIDENHAIN IP 手册对 12.5Mbps 只允许 `clk_rxtx = 100MHz` 或 `200MHz`；**150MHz 不在允许表内**，只能作为 bench 验证/临时方案，不建议量产。

2. **`cfg_dec` 必须与 `cfg_clkdiv` 匹配**  
   当前：
   ```text
   cfg_clkdiv = 16
   cfg_dec    = 9 / 18 / 19 / 26
   ```

3. **`cfg_wd_timeout` 按 `clk_sys` 换算**  
   当前 `clk_sys=100MHz`，`4000` 对应 40µs；如果 `clk_sys` 改为 50MHz，需要改为 `2000`。

4. **FIFO 位宽是 138bit**  
   旧文档中的 134bit 是早期版本，143bit 是删除错误位死副本之前的版本；当前 `encoder_sw` 的 `LPM_WIDTH=138`，位域按第 5 节排列。

5. **`i_use_endat3` 不能直接当作未同步的异步复位使用**  
   已分别同步到 100MHz/120MHz 域；FIFO 的 `aclr` 同步器也已打开。

6. **改时钟后必须 clean rebuild**  
   只改 `e3_master_pll.vhd` 或只改 `cfg_clkdiv` 都可能出现 PLL 实际输出与 RTL 配置不一致，表现为“完全无法通信”。修改后建议清理 `db/`、`incremental_db/` 再全编译。

7. **请求码**  
   当前代码为 `0x09`；如果后续确认应使用 `0x0C`，需要同步修改 `EncoderTop.v` 并验证整帧长度仍小于 62.5µs。
