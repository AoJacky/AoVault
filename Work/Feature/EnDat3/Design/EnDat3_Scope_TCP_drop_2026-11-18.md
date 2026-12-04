# EnDat3 调试时上位机卡顿 —— Venus/TCP 连接异常分析

日期：2026-11-18
状态：根因定位至工具侧 / 电气链路二选一，固件代码路径已排除；需一次带日志的复现或电气检查收敛。
结论一句话：**卡顿不是 EtherCAT、不是编码器协议、不是驱动器 Venus handler 卡死 —— 是 _1 的 TCP(:5000) 连接被驱动器反复 RST 关闭，配合上位机自身两个 bug（SciChart 重绑异常、Scope 上传失败后 "Capture in progress during upload" 死状态）造成。_2（SmartAbs）零异常。**

## 背景与现象

- 调试通道 = ABB Motion WorkBench（Venus）→ Ethernet TCP 192.168.0.1:5000（RPC over TCP，`rpc.over.tcp.c`），不经 EtherCAT。
- 上位机操作：纯监视位置/状态 + Venus Scope 捕获/上传。用户体感"界面/按钮变钝"，**位置曲线连续递增**、无故障记录（EncErr/EncState 恒 0）。
- 现象只发生在 `E550-EP 400V_1`（EnDat3，192.168.0.1）；同一会话中 `_2`（SmartAbs）零掉线、零异常（日志仅 1102 个 PTXML datums 加载记录，无任何 *E*/*W* 行）。
- 掉线时点高度集中在活跃调试期：13:58→14:41（16 次）、15:46→16:31（11 次）；其余为刷写会话中的正常掉线。

## 证据链

### 上位机日志（ABBMotionWorkBench_20261118_0.log，623 行）

1. **61 次** `E550-EP 400V_1 has lost TCP connection`，全部 _1；_2 零次。
2. **9 次** `VenusGraphing...UploadCaptureDataDelay() ... Venus Scope Get Captured Data got exception`，全部同一错误：
   `Recv data from 192.168.0.1 failed, Unable to read data from the transport connection: 远程主机强迫关闭了一个现有的连接。`
   ⇒ **驱动器在 Scope 上传读数据中途主动 RST**（直连链路，无中间设备；10054 = 对端 RST）。
   相邻日志（13:58.09.367 → .389 失联、14:36.21.657 → .670 失联、14:41.22.144 → .157 失联、14:02/14:05/14:07/14:12/14:18、16:01.26）均为此模式。
3. **3 次** `StartCapture ... Exception occurred: Capture in progress during upload`（13:54.13、14:01.02、14:08.56）—— 上传一次失败后，工具把自己卡死在"upload 进行中"，**后续所有捕获请求被拒**，即用户体感的"卡"。
4. **10 次** SciChart `Cannot perform this operation when binding is detached` 未处理 dispatcher 异常，全部紧随 **重连**（11:34.13 失联 → 11:34.43 异常 ×4；14:41.22 失联 → 14:42.16 异常 ×6 等）或 **切换到 _1 设备视图**（15:37.22 set_SelectedDevice(1) → 15:37.25 异常；15:46.00 切换 → 15:47.03 异常）。SciChart 是重绑时注解标签解绑的**上位机 bug**。
5. 每次掉线后工具 UDP 广播重新发现并自动重连（1~10 秒），所以掉线表现为数秒冻结，而位置曲线恢复后继续递增。

### 驱动器代码（可见范围核查完毕）

- `rpc.over.tcp.c`：端口 5000 串行 RPC，一次一个调用在途（`bCallInProgress`）。
- `Application/eCos/Source/tcp.c`：连接仅三种关闭路径：
  1. 空闲 20 s（`TCP_SERVER_C_IDLE_TIMEOUT`，`TcpClientIdleTimer` → 打印 `TcpClientClose: Timeout` → `TcpClientClose`）；
  2. 发送阻塞 2 s（`TCP_SERVER_C_TX_TIMEOUT`，`TcpClientWrite` 中 `lwip_send` 持续 `EWOULDBLOCK` 超时 → 打印 `Timeout` → `TcpClientClose`）；
  3. lwIP send/recv 硬错误 → `TcpClientClose`（**无任何日志**）。
  关闭时收缓冲有未读数据 → lwIP 发 **RST**（上位机看到的 10054 由此而来）。
- **无任何阻塞的 Venus handler**：1102 个 ICM 对象中编码器相关项（`_readAbsoluteEncoderMultiTurns`、`_readEncoderState`、`_readEncoderError` 等）均为 `ENC_Instance.c` 的非阻塞 `Get()`（内部 `ENC_eGetPara` → 读 RAM）；其余为 `excelGen.c` 生成的 WEAK 桩直接读 `variable_*_gen`。`bFlagReadEncE2ROM`（`EncoderMemoryOperationControlword` 写 LOAD/SAVE 触发）在 EnDat3 路径（`ENC_Endat3.c`）中**无人消费**。
- **Scope 链路非阻塞**：`CaptureDataBlock`(0x02500009) → `_getCaptureDataBlock`（`SCOPE_Instance.c:154`）→ `SCOPE_n32GetCaptureDataBlock`（`SCOPE.c:601`）—— 非阻塞分块拷贝；捕获未到 IDLE 时 `CHECK_CAPTURE_PROCESS`（`SCOPE.h:209`）立即返回 `ecCAPTURE_IN_PROGRESS`（`*pnOutSize = 3`，不复制数据），不等待、不自旋。
- EnDat3 固件侧处理比 SmartAbs 更轻（轻适配器、无 per-frame 中断）；MCU 无阻塞等待编码器应答路径。
- ⇒ **驱动器 Venus 栈不可能因为 EnDat3 而"变慢卡死"**；驱动器 RST 只能是被动结果：PC 停止 drain socket / 链路层错误 / 空闲或 TX 超时。

## 根因候选（两个，数据不足，需收敛）

- A. **链路层 / EMI**：EnDat3 12.5 MHz LVDS 奇次谐波 12.5/37.5/62.5 MHz 与 100BASE-TX 频段（0~62.5 MHz）重叠；若 _1 编码器线与直连网线并排/同槽，或网口/水晶头接触不良，轻流量被 TCP 重传自愈，**大批量传输（Scope 上传）则反复超时 → 2 s TX 超时或 lwIP 硬错误 → RST**。解释全部观察（仅 _1、仅大流量、纯监视不卡、_2 好）。
- B. **上位机抽取停滞**：Scope 数据泵进 SciChart 管线时抛未处理异常 → 数据线程停滞/循环重试 → PC 不 drain socket → 驱动器 TX 2 s 超时或 20 s 空闲超时关闭（收缓冲有未读数据 → RST）。日志中 SciChart 紧随重连出现（重连是因、异常是果），但"SciChart 停滞→不 drain→RST"这一半不能排除。

## 已排除

EtherCAT（调试通道 Venus/TCP:5000，EtherCAT 两模式逐字节一致、与编码器协议无关）；Venus handler 死循环/慢（已核查）；EnDat3 固件阻塞（无阻塞路径）；20 s 空闲误触发正常流量；上位机"位置连续递增"不掉线假象（61 次掉线均被自动重连，表现为秒级冻结）。

## 已执行 / 无法执行

已完成：日志全量分析、驱动器/Scope 代码核查、EtherCAT 排除、备选报案。
无法执行（均受客观限制）：抓包（不可行）；驱动器侧日志（取不到）；Scope 删编码器对象 A/B；刷 SmartAbs 固件 A/B；走线/屏蔽检查。

## 下一步（按性价比）

1. **上位机工具组缺陷报告**（见附录）：附 `ABBMotionWorkBench_20261118_0.log`。修复：① upload 失败/异常后复位 "Capture in progress" 状态机；② SciChart annotation 解绑异常（重连/切换设备视图时重建图表的注解重绑）；③ Scope 上传 ECONNRESET 复现与修复。
2. **一次性定性测试**（需固件组配合）：复现时打开驱动器日志输出（确认 `LOG(LOG_ON,...)` 输出通道为 SD/UART），逐次掉线对照：
   - 出现 `Timeout` → PC 不 drain → 工具侧；
   - 出现 `TcpClientClose: Timeout` → 工具停止发送（空闲）→ 工具侧；
   - **完全没有对应日志** → lwIP 硬错误 → 链路层/EMI（假设 A）。
3. **电气检查**（唯一能把锅摘下或落定的动作）：_1 EnDat3 编码器线与网线是否并排/同线槽/同扎带；网口水晶头与屏蔽层接地；_2 布局对比。
4. **规避**：_1 避免 Venus Scope，只做纯监视；必须捕获时降大捕获点数/采样率或剔除编码器对象；**每次上传失败后重启工具**（清除 "Capture in progress" 死状态）。
5. **不要**：动 `tcp.c` 的 20 s/2 s 超时（通用参数，治标且影响所有通道）；动 EnDat3 协议/CRC/HPF 门控；为此改 Venus handler（无收益，无法解决工具停滞/链路损坏）。

## 附录：提交给上位机工具组的缺陷报告（可直接抄送）

标题：E550 EnDat3 驱动器（192.168.0.1）Venus Scope 上传中断 —— 驱动器 RST + 工具自锁

复现：用 ABB Motion WorkBench 连接 `E550-EP 400V_1 @192.168.0.1`（EnDat3 编码器配置），打开 Venus Scope，捕获后执行上传（Upload Capture Data）。
现象：
1. 上传读数据被对端 RST：`Venus Scope Get Captured Data got exception ... Recv data from 192.168.0.1 failed, Unable to read data from the transport connection: 远程主机强迫关闭了一个现有的连接。`（日志 11/18 13:58/14:02/14:05/14:07/14:12/14:18/14:36/14:41/16:01 共 9 次，均在 Scope 上传时段）。
2. 失败后工具进入不可恢复状态：`StartCapture ... Exception occurred: Capture in progress during upload`（13:54/14:01/14:08），此后捕获一律被拒，界面"按钮变钝"，只能重启工具。
3. 每次重连/切换设备视图后出现 SciChart 未处理 dispatcher 异常：`Cannot perform this operation when binding is detached`（LineAnnotationWithLabelsBase.Attach / OnXAxesCollectionChanged，11:34/14:42/15:37/15:47）。
4. 同会话中 SmartAbs 驱动器 `E550-EP 400V_2` 无任何同类事件；纯监视（不开 Scope）时 _1 也不掉线。
期望：上传失败后复位 upload 状态机；图表重建时正确重绑 annotation；Scope 数据泵送不抛未处理异常。
附件：ABBMotionWorkBench_20261118_0.log（约 623 行，2026/11/17 20:00 – 11/18 16:56）。

## 遗留 / 免责

A（EMI/链路）与 B（工具停滞）未裁决：缺抓包、缺驱动器日志、无法 A/B。无论哪个成立，结论都指向**工具侧或 _1 电气链路**，不在 Mars_Servo_FPGA / Mars_Servo_SW 固件代码内，也不在 EnDat3 协议实现内。
