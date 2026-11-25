---
title: "EnDat3 开发汇报 PPT 模板"
type: Report
date: 2026-11-09
tags: [工作, EnDat3, 汇报, PPT]
source: "工作笔记"
---

# EnDat3 开发汇报 PPT 模板

> 配套文件：
> - `EnDat3开发汇报_模板.pptx`：已生成的 16:9 模板（27 页）
> - `make_endat3_ppt.py`：生成脚本，改完内容后执行 `python make_endat3_ppt.py` 可重新生成
>
> 使用建议：
> 1. 封面、目录、章节页可直接替换为公司统一模板；
> 2. 图表占位页（架构图、状态机、时序图）建议替换为 Visio / draw.io / 截图；
> 3. 标有 `⚠️ 待确认` 的内容，汇报前按最新实测结果更新；
> 4. 汇报人、日期、版本号在封面页替换。

---

## 1. 封面

- 主标题：EnDat3 编码器集成开发汇报
- 副标题：阶段一：单圈 23bit 位置 / 速度链路打通
- 汇报人：________
- 日期：2026-11
- 版本：V0.1

**讲稿**：本次汇报覆盖 EnDat3 在 E550 Mars 平台上的 FPGA + MCU 集成，重点说明阶段一的方案、关键问题、验证结果和下一步计划。

---

## 2. 目录

| 序号  | 章节      | 内容                      |
| --- | ------- | ----------------------- |
| 01  | 项目背景与目标 | 为什么做、阶段一目标与约束           |
| 02  | 总体方案    | FPGA + MCU 分层与关键决策      |
| 03  | FPGA 实现 | 协议核、双协议切换、CDC、时钟        |
| 04  | MCU 实现  | ENC 框架、EnDat3 状态机、参数链路  |
| 05  | 关键问题与解决 | INIT、bit15、时序、测速尖峰      |
| 06  | 验证结果    | 位置、速度、角度、故障             |
| 07  | 资源与时序   | LE / DSP / Memory / STA |
| 08  | 风险与计划   | 当前限制、阶段二与下一步            |

---

## 3. 项目背景与阶段一目标

**背景**

- E550 Mars 平台需要支持 EnDat3 绝对值编码器
- 现有协议：ServoSense / SmartAbs / AbsEncoder
- EnDat3 由 HEIDENHAIN IP 实现，FPGA 侧新增协议通道
- MCU 侧必须复用现有 ENC 框架，避免影响存量协议

**阶段一目标**

- 单圈 23bit 绝对位置（32bit HPF 截断到 23bit）
- 位置 / 速度 / 机械角 / 电角度可用
- 故障检测：CRC、超时、协议不匹配
- 参数可选择 Protocol=2、Type=7
- 不改动 SmartAbs / ServoSense 行为

**建议配图**：E550 平台编码器协议演进图，或现有 Encoder 框架框图。

---

## 4. 关键约束与设计决策

| 维度 | 约束 / 决策 | 原因 |
|---|---|---|
| 协议位置 | FPGA 实现协议栈，MCU 只做薄适配 | 复用 HEIDENHAIN IP，降低 MCU 风险 |
| 位置单位 | 统一 23bit，ENCRES=23 | 复用现有 SpeedScl / PosSpdCoef |
| 绝对模式 | 单圈、Rotary | 阶段一不支持多圈 |
| 编码器速率 | 12.5MHz 固定 | 编码器侧固定 Baud |
| 时钟 | clk_sys=100MHz, clk_rxtx=150MHz | 兼顾 PHY 采样分辨率与 timing margin |
| 协议选择 | MCU 下发 i_enc_request_control[15] | FPGA 不再强制 EnDat3 |

**阶段一最小落地范围**

- FPGA：EnDat3 通道 + 23bit 位置 + CRC/超时状态
- MCU：`ENC_PROTOCOL_ENDAT3` + `ENC_TYPE_ENDAT3_STABS_23BIT` + `ENC_Endat3.c/h`
- 参数：`EncoderResolution=2^23`，`AbsoluteSystemSelection=Rotary`

---

## 5. 总体方案架构

**建议配图**：FPGA + MCU 分层架构图（PPT 中已画简版，可替换为正式图）。

FPGA：

- EnDat3 Master（`e3_master_basic_top`）
- Response Parser（`e3_rsp_parser_32`，CRC8）
- EncoderSwitch + 143bit Async FIFO
- EncDeltaCalu / SpeedCalc（120MHz）

MCU：

- `ENC.c`：协议分发 + FPGA 寄存器搬运
- `ENC_Endat3.c/h`：纯协议状态机
- `ENC_Feedback / ENC_Fault / ENC_IF`
- `FPGA.h / FPGA_Desc.h` 寄存器接口

**数据流**：FPGA 位置/状态 → EncoderSwitch/FIFO → 120MHz 系统域 → MCU ENC → 用户单位位置/速度。

**协议选择**：MCU 下发 bit15，FPGA 不再强制。

---

## 6. FPGA 实现（1）：协议核与响应解析

- `e3_master_basic_top`：HEIDENHAIN EnDat3 master 封装
  - PHY：Manchester 收发，150MHz 采样
  - FSM：请求/响应、HPF/LPH/LPF 帧
- `e3_rsp_parser_32`：32bit 响应解析
  - HPF：位置 / 多圈 / 状态 / CRC
  - LPH / LPF：状态、FID、背景响应
  - CRC8：poly 0xA7，bit_reverse
- 请求码 `0x09`，watchdog `40µs`
- 位置输出：`hpf_st[31:0]` → 取 `hpf_st[31:9]` 为 23bit
- 多圈：`hpf_mt`（阶段一为 0）
- 状态：`hpf_status` / CRC error

**关键数字**：0x09 请求码、40µs watchdog、12.5MHz 编码器 Baud。

---

## 7. FPGA 实现（2）：双协议切换与跨时钟域

- `EncoderTop`：AbsEncoder + EnDat3 双路例化
- `EncoderSwitch`：协议 mux + 143bit 异步 FIFO
  - 写侧：`clk_sys` 100MHz
  - 读侧：`Clk` 120MHz
  - 每帧单次读 + 数据保持
- `i_use_endat3` 分别 2FF 同步到两个时钟域
- 避免连续读 FIFO 造成位置/CRC 错位

**时钟域**：

| 时钟域 | 频率 | 主要逻辑 |
|---|---:|---|
| 系统域 | 120MHz | EncoderSwitch 读侧、EncDeltaCalu、SpeedCalc、控制环 |
| EnDat3 系统域 | 100MHz | e3_master FSM、parser、FIFO 写侧 |
| EnDat3 PHY 域 | 150MHz | Manchester PHY |

---

## 8. FPGA 实现（3）：时钟方案

| 时钟 / 参数 | 值 | 用途 |
|---|---|---|
| ClkIn | 50MHz | 主 PLL / EnDat3 PLL 参考 |
| clk_sys | 100MHz | EnDat3 FSM / parser / FIFO 写 |
| clk_rxtx | 150MHz | Manchester PHY 采样 |
| cfg_clkdiv | 12 | 150 / 12 = 12.5MHz |
| cfg_dec_0..3 | 6 / 13 / 14 / 20 | short / long 解码窗口 |
| cfg_wd_timeout | 4000 | 40µs @100MHz |
| 请求码 | 0x09 | 24bit `{16'h0000, 8'h09}` |

**为什么选 150MHz**

- 100MHz：采样点少，PHY error 偏多
- 200MHz：采样点多，但 Cyclone 10 LP timing 余量小
- 150MHz：折中，12.5MHz Baud 不变
- dec 窗口覆盖 short≈12、long≈18

**结论**：在不改变编码器 12.5MHz 波特率的前提下，提高 PHY 采样分辨率，同时保留可接受的时序余量。

---

## 9. MCU 实现（1）：软件架构

- `ENC.c`：协议分发 + FPGA 寄存器搬运
- `ENC_Endat3.c/h`：纯协议状态机
  - 不包含 `ENC.h` / `FPGA.h`
  - 不直接访问 `T_ENC`
  - 只依赖 `STD_Types.h`
- `ENC_Fault.c` / `ENC_IF.c` / `ENC_Feedback.c`：增加 EnDat3 分支
- 只新增 2 个文件，CMake 自动收集

**输入/输出**

- `T_EncEndat3Input`：State / Error / ClearReq
- `T_EncEndat3Output`：FeedbackEnable
- `ENC_Endat3_Init / Process / Reset`

**`ENC.c` 只做**

- 读 `FPGA_tGetEncState / EncErr`
- 调用 `ENC_Endat3_Process`
- 写回 `bFlagInitFeedbackEnable`

---

## 10. MCU 实现（2）：EnDat3 状态机

**INIT → OP → FAULT**

- INIT：100ms 启动延迟，覆盖 FPGA/PHY 稳定时间
- OP：解码 `EncState / EncErr`，检测超时 / CRC / 通信错误
- FAULT：屏蔽反馈，等待上层清故障；清故障后重新走 INIT

**建议配图**：状态机图（PPT 中已有简版）。

**代码位置**：`ENC_Endat3_Process()`，T2 任务（8kHz）调用。

---

## 11. MCU 实现（3）：参数与位置/速度链路

| 参数 / 变量 | 值 / 说明 |
|---|---|
| `EncoderProtocolSelection` | 2 = EnDat3 |
| `EncoderType` | 7 = EnDat3 单圈 23bit |
| `EncoderResolution` | 8,388,608 (2^23) |
| `AbsoluteSystemSelection` | 1 = Rotary |
| `SpeedScl` | 1,966,080 |
| `PosSpdCoef` | 保持不变（23bit 单位） |

**位置链路**

```text
FPGA PosMotorEnc → FPGA_n32GetEncPos()
        → u32SingleTurnPos = 0..8,388,607
        → ENC_FBK_vAbsRotaryModeHandler()
        → n32EncoderuserFb = 用户单位位置
```

**速度链路**

```text
FPGA SpdFdb (0.0001rpm) → FPGA_n32GetSpdDirFbk()
        → ENC_vMainFunction() 100ms 窗口平均
        → n16ActualSpeed
```

**注意**：`n32EncoderuserFb` 会受电子齿轮、进给常数、位置范围限制、回零/反馈偏移影响；调试时需同时看 `u32SingleTurnPos` 与这些配置。

---

## 12. 关键问题 1：系统卡在 INIT

**现象 / 原因**

- 系统上电后一直停留在 INIT
- `ENC_bIsReadRomDone()` 等待 `bFlagReadEncE2RomDone`
- EnDat3 没有 EEPROM/ID 读取流程，标志永远不置位

**解决 / 结果**

- EnDat3 初始化时置 `bFlagReadEncE2RomDone = TRUE`
- `ENC_bIsReadRomDone()` 对 EnDat3 直接返回 TRUE
- 系统正常离开 INIT，位置/速度链路启动

**经验**：协议薄适配层必须显式满足公共框架的初始化完成条件，不能假设所有协议都有 ROM 读取流程。

---

## 13. 关键问题 2：bit15 初始化顺序

**现象**

- FPGA 不进入 EnDat3，无位置 / 无测速

**原因**

- FPGA 不再强制 `i_enc_request_control[15]`
- MCU 在 `ENC_vInit` 里写 bit15
- 但 `ENC_vInit` 早于 `FPGA_vInit`
- `FPGA_vInit` 的 `memset` 把 `tCtrlCommand` 清零
- 结果：bit15=0 → 一直走 AbsEncoder

**解决**

- 把 bit15 设置移到 `ENC_vMainFunction()` 的 EnDat3 分支
- 该函数在 `FPGA_vFastUpdateOut()` 之前执行
- 条件：`Protocol=ENDAT3` 且 `Type=ENDAT3`

```c
T_EncReqCmd.bit.Endat3Sel =
    CFG_bIsEncTypeInProtoSel(eEncType, ENC_PROTOCOL_ENDAT3) ? 1 : 0;
```

---

## 14. 关键问题 3：时序收敛

**现象**

- SEED 1 下唯一负 slack：`-0.033ns`
- 路径：`SpdRegu Mult36 → KpResult[43]`

**分析**

- 与 bit15 逻辑无关
- netlist 微调后 fitter 把该临界路径放远，属于布局问题

**处理**

| Seed | Worst setup |
|---|---:|
| 1 | -0.033ns |
| 2 | -0.003ns |
| 3 | +0.062ns |
| 4 | -0.159ns |
| **5** | **+0.321ns** |

- 最终：TNS=0，所有 corner 均为正
- `SEED 5` 已写入 QSF

**注意**：后续 RTL/约束变化后需重新检查 STA，不要盲目沿用 seed。

---

## 15. 关键问题 4：测速丢帧 / 尖峰

| 问题 | 根因 | 解决 |
|---|---|---|
| 速度毛刺 / 尖峰 | `DeltaData` 偶发 0，下一拍补 2 倍 | 修正 FIFO 每帧单次读 + 数据保持 |
| PHY error | 100MHz 采样点少，边沿抖动落到判决边缘 | `clk_rxtx` 提升到 150MHz，Baud 仍 12.5MHz |
| Strobe / 帧超时 | 请求帧过长 / watchdog 过大 | 请求 0x09，watchdog 40µs |
| 位置错位 | FIFO 连续 pop，采到旧条目 | 写侧 toggle 同步 + `rd_pending` 门控 |

**验证**：SignalTap 看 `o_status[4:1]=0`、`o_rsp_frame_wr` 每 62.5µs 一个、`DeltaData` 不出现 0/2 倍交替、`SpeedActual≈10000×n`。

---

## 16. 当前验证结果

| 验证项 | 预期 / 结果 | 状态 |
|---|---|---|
| Raw single-turn 位置 | 0 .. 8,388,607（转一圈） | ✅ |
| 速度反馈 | 100rpm ≈ 1,000,000（0.0001rpm） | ✅ |
| MecAng / ElecAng | MecAng 0..65535；ElecAng 每圈 P 次 | ✅ |
| CRC / 超时故障 | 注入后报对应故障 | ✅ |
| 断电重启 | 参数保持，重新初始化正常 | ✅ |
| `n32EncoderuserFb` 范围/零点 | 受齿轮/进给/范围/回零偏移影响 | ⚠️ 待确认 |
| PHY / Strobe 故障映射 | FPGA `o_status` 尚未完整映射 | ⚠️ 阶段二 |

**讲稿**：raw 位置与速度已打通；`n32EncoderuserFb` 的范围/零点问题正在确认配置，重点检查电子齿轮、进给常数、位置范围限制、回零/反馈偏移。

---

## 17. 资源占用与时序

| 指标 | 结果 |
|---|---|
| LE | 18,925 / 24,624（77%） |
| DSP 9-bit | 102 / 132（77%） |
| Memory bits | 132,976 / 608,256（22%） |
| PLL | 2 / 4 |
| Worst setup | +0.321ns @ Slow 125C，clk[0] |
| TNS | 0.000 |
| 所有 corner | 均为正 |
| Fitter seed | 5 |

**结论**

- 资源满足 Cyclone 10 LP 10CL025
- 时序收敛，SEED 5 可复现
- 后续改 RTL 需重新 STA

---

## 18. 当前限制与风险

**功能限制**

- PHY / Watchdog / Strobe 未完整映射到 MCU
- `EncProtocol` 未连接，`EncId` 恒 0
- 多圈、参数读写、EEPROM/ID 未支持
- 运行时协议切换未做
- 位置模式 `PosRef` 单位仍需确认

**工程风险**

- 用户位置范围/零点受齿轮、进给、回零偏移影响
- HEIDENHAIN IP 版权与交付合规
- `SEED 5` 是布局结果，RTL 改动后需重跑
- 现场 PHY 余量需长期验证
- 不同编码器分辨率/型号需参数化

---

## 19. 下一步计划

| 优先级 | 事项                          | 目标                                    |
| --- | --------------------------- | ------------------------------------- |
| P0  | 确认 `n32EncoderuserFb` 范围/零点 | 定位齿轮/进给/范围/回零偏移配置                     |
| P1  | PHY / WD / Strobe 故障映射      | MCU 能看到完整 EnDat3 状态                   |
| P1  | 多圈支持                        | `ENC_TYPE_ENDAT3_ELEC_MTABS_23_16BIT` |
| P2  | 参数读写 / EEPROM / ID          | 通过 FPGA request/response              |
| P2  | 运行时协议切换                     | 伺服 OFF、无故障时允许                         |
| P2  | Watchdog / 请求码可配            | MCU 寄存器可配                             |

**阶段路线**

- 阶段一：单圈 23bit 位置/速度打通
- 阶段二：多圈、参数、故障完整映射
- 阶段三：运行时切换与现场验证

---

## 20. 总结

- EnDat3 协议由 FPGA 实现，MCU 只保留薄适配层
- 阶段一完成单圈 23bit 位置、速度、机械角/电角度链路
- 关键问题已闭环：INIT 卡死、bit15 初始化顺序、时序 seed、测速丢帧
- 资源与时序满足 Cyclone 10 LP 10CL025：LE 77%、DSP 77%、worst setup +0.321ns
- 当前遗留：用户位置范围/零点确认、PHY/Strobe 故障映射、多圈与参数读写

**结论**：阶段一目标基本达成，具备进入阶段二（多圈/参数/完整故障）的条件。

---

## 21. Q & A / 附录

**关键文件清单**

FPGA：

- `EncoderTop.v`
- `EncoderSwitch.v`
- `e3_master_basic_top.v`
- `e3_rsp_parser_32.v`
- `WriteReg1.v`
- `PmsmCtrlTop_Mars.v`
- `PmsmCtrlTop_Mars.qsf` / `.sdc`

MCU：

- `ENC_Endat3.c/h`
- `ENC.c`
- `ENC_Fault.c`
- `ENC_IF.c`
- `ENC_Feedback.c`
- `CFG_Generic.h`
- `CFG_MotorRating.h`
- `APITableMars/APIDefinitions_E550_EP_*.xml`
- `CmakeModules/addServoCommon.cmake`

---

## 22. 汇报前需要补充/确认的内容

- [ ] 汇报人、日期、版本号
- [ ] 架构图替换为正式 Visio / draw.io 图
- [ ] 示波器 / SignalTap 截图（位置、速度、CRC）
- [ ] 台架实测数据（100rpm、位置范围、故障注入）
- [ ] `n32EncoderuserFb` 范围/零点问题的最终结论
- [ ] 资源与时序以最终 bitstream 为准
- [ ] 公司模板 / Logo / 配色
