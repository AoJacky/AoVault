# TouchProbe 模块功能与接口

## 1. 分析范围

第 1～12 节基于 `Venus_Servo_FPGA` 版本 `f956ae62` 和 `Venus_Servo_SW` 版本 `517b411cc` 的源码静态分析，未对原产品执行仿真或板级验证。第 13 节另行记录向 `FW_FPGA` 的独立模块移植及其验证；第 14 节记录 Σ-7 外部锁存设计的参考分析。FPGA 源目录名为 `TrouchProbe`，不是 `TouchProbe`。软件部分针对 `E530_EC` / `E530_EC_400` 条件编译路径，两个仓库的实际发布配对版本和板级兼容性尚未验证。

- 顶层：[TouchProbeTop.v](../../../E530/Venus_Servo_FPGA/src/Application/ECAT/TrouchProbe/TouchProbeTop.v)
- 边沿捕获：[TouchProbeLatch.v](../../../E530/Venus_Servo_FPGA/src/Application/ECAT/TrouchProbe/TouchProbeLatch.v)
- 工程实例：[Jupiter EC 400V 顶层](../../../E530/Venus_Servo_FPGA/src/Top/E530_Jupiter_top/PmsmCtrlTop_EC_400V.v)、[Mercury EC 200V 顶层](../../../E530/Venus_Servo_FPGA/src/Top/E530_Mercury_top/PmsmCtrlTop_EC_200V.v)

尽管仓库名为 Venus，当前代码中 `TouchProbeTop` 实例位于上述 Jupiter 和 Mercury EC 顶层；[Venus PTI 顶层](../../../E530/Venus_Servo_FPGA/src/Top/E530_Venus_top/PmsmCtrlTop_PTI_200V.v)中未找到该模块实例。因此，不能将下述寄存器映射直接推定为 Venus PTI 产品功能。

## 2. 功能概览

模块提供两个独立的数字输入触发通道：

1. `TPCtrlWord` 分别选择两个通道的数字输入。
2. `PwmDir` 变化时更新 16 位计数器；每拍根据 PWM 方向更新 PWM 计数值。
3. 所选数字输入发生上升沿或下降沿时，各通道分别保存一组 PWM 计数值和方向变化计数。
4. 另有一组与触发通道**无关**的位置缓存：当 `Position` 发生变化时，输出上一组保存的位置和多圈数。

这里的 `PwmPeriodCount` 统计的是 `PwmDir` 的**变化次数**，不能仅凭名称认为它严格等于完整 PWM 周期数。两个通道可选择同一输入，事件时各自更新对应结果。当前实现没有事件有效位、次数统计、FIFO 或独立的上升沿 / 下降沿选择；新事件会覆盖该通道旧结果。

## 3. 顶层接口

参数 `N` 为位置位宽，默认 20；Jupiter 和 Mercury 的顶层分别将 `ENCRES` 传入，当前均定义为 23。

| 端口 | 方向 | 位宽 / 类型 | 作用 |
| --- | --- | --- | --- |
| `Clk` | 输入 | 1 | 所有寄存器使用上升沿。频率由系统提供，模块本身未指定。 |
| `nReset` | 输入 | 1 | 异步低有效复位；内部寄存器及锁存结果清零。 |
| `TPCtrlWord` | 输入 | 16 | 两路 DI 选择配置，具体见第 4 节。 |
| `DiStatus` | 输入 | 6 | 数字输入状态；实例中接 `DIFlt`。 |
| `PwmDir` | 输入 | 1 | PWM 方向；变化沿用于增加 `PwmPeriodCount`。 |
| `Pwm_Count` | 输入 | 17，有符号 | PWM 输入计数。 |
| `PwmPeriod` | 输入 | 16，无符号 | PWM 周期参数，参与方向为 1 时的差值计算。 |
| `Position` | 输入 | `N`，无符号 | 编码器单圈位置。 |
| `MutiTurn` | 输入 | 16，无符号 | 多圈数；名称沿用 RTL 拼写。 |
| `Position_Latch` | 输出 | `N`，寄存器 | `Position` 变化时输出上一次保存的 `Position`。 |
| `MutiTurn_Latch` | 输出 | 16，寄存器 | 与上一保存位置对应的保存多圈数，仅在 `Position` 变化时更新。 |
| `PwmAbsCountLatch1` | 输出 | 17，有符号 | 通道 1 事件捕获的 `PwmAbsCount`。 |
| `PwmPeriodCountLatch1` | 输出 | 16，无符号 | 通道 1 事件捕获的 `PwmPeriodCount`。 |
| `PwmAbsCountLatch2` | 输出 | 17，有符号 | 通道 2 事件捕获的 `PwmAbsCount`。 |
| `PwmPeriodCountLatch2` | 输出 | 16，无符号 | 通道 2 事件捕获的 `PwmPeriodCount`。 |
| `PwmPeriodCount` | 输出 | 16，无符号，寄存器 | 累计 `PwmDir` 变化，溢出后按 16 位回绕。 |
| `PwmAbsCount` | 输出 | 17，有符号，寄存器 | 每拍更新的 PWM 变换计数。 |

`TouchProbeLatch` 是内部子模块，输入为时钟、复位、两路已寄存的 `Di_Trigger` 以及当前两种 PWM 计数，输出为上述四个通道锁存值；边沿识别与两路结果寄存器均在该子模块实现。

## 4. 控制字定义

| 位域 | 功能 |
| --- | --- |
| `[2:0]` | 通道 1 输入选择。 |
| `[5:3]` | 通道 2 输入选择。 |
| `[15:6]` | `TouchProbeTop` 中未使用。 |

两个选择字段使用相同编码：

| 值 | 所选状态 |
| --- | --- |
| `0` | 通道内部触发信号被置零，不选择 DI。 |
| `1` 至 `6` | 分别选择 `DiStatus[0]` 至 `DiStatus[5]`。 |
| `7` | 索引为 `DiStatus[6]`，超出 6 位输入范围；仿真通常产生未知值，不应使用。 |

配置变化也可能改变内部触发信号，因此切换输入或将原本为高的通道关闭，可能产生一次边沿捕获。复位后若选择的 DI 为高，采样到高电平也可能产生上升沿捕获。

在 Jupiter / Mercury 的集成中，`DiStatus` 接已过滤的 `DIFlt`，`TouchProbeTop` 自身没有去抖、额外同步或极性反转。Jupiter 的状态读取 `Data22` 使用 `~DIFlt`，但 TouchProbe 接的是未反转的 `DIFlt`；物理输入极性须结合外围电路和滤波模块确认。

## 5. 时序与数据语义

### 5.1 PWM 计数

每个 `Clk` 上升沿：

- 若 `PwmDir` 与上一拍寄存的 `PwmDirPrev` 不同，`PwmPeriodCount` 加一，否则保持。复位将两者置零；若释放复位后采样到 `PwmDir=1`，会计入一次变化。
- 若 `PwmDir=0`，`PwmAbsCount` 更新为 `Pwm_Count`；若 `PwmDir=1`，更新为 `PwmPeriod - Pwm_Count`。
- 结果存入 17 位寄存器；应注意输入宽度、混合有符号 / 无符号表达式及 17 位结果范围，不要假定已做饱和或范围检查。实际 PWM 生成模块输出 `Pwm_Count = {2'd0, PwmCount}`，具体系统取值仍应以该模块配置为准。

### 5.2 DI 捕获延迟

假设输入和控制字在某个采样边沿 `k` 前稳定：

1. 边沿 `k`：`TouchProbeTop` 将所选 `DiStatus` 寄存到 `Di_Trigger1/2`。
2. 边沿 `k+1`：`TouchProbeLatch` 比较寄存后的触发信号与其上一拍值，通过异或检测任意方向变化，并将**边沿前已有的** `PwmAbsCount` 和 `PwmPeriodCount` 写入对应通道结果。
3. 由于非阻塞赋值，`k+1` 同一边沿新计算的 `PwmAbsCount` 和新增加的 `PwmPeriodCount` 不会进入本次锁存。保持状态不变时锁存结果不更新。

输入与时钟不满足建立 / 保持时间、输入短于采样间隔或存在跨时钟域时，准确捕获不能由此模块单独保证。

### 5.3 位置缓存

仅当 `LastPosition != Position` 时，`Position_Latch <= LastPosition`、`MutiTurn_Latch <= LastMutiTurn`，同时把当前 `Position` / `MutiTurn` 保存为下一次的旧值。多圈数单独变化而位置不变时，两个缓存及输出都不会刷新；首次位置从复位值 0 改变时，输出仍是初始的零值。位置缓存与两个 DI 触发边沿没有直接连接，**不是该边沿发生时的编码器位置快照**。

## 6. MCU 寄存器映射

下表地址为 RTL 中寄存器译码使用的 12 位 `Addr` 值，不直接等同于 MCU 物理字节地址；物理地址和总线时序需结合系统地址映射确认。

| 译码地址 | 访问 | Jupiter / Mercury EC 连接内容 |
| --- | --- | --- |
| `0x0D8` | 写 | `TouchProbeIndex`，连接 `TPCtrlWord`；复位值为 0。该写寄存器处于 `ifndef E530_PTI_200V` 条件内。 |
| `0x137` | 读 | `Position_Latch[15:0]`。 |
| `0x138` | 读 | `Position_Latch[22:16]`，其余高位补零；这里按当前 `ENCRES=23` 的两种顶层描述。 |
| `0x139` | 读 | `PwmAbsCountLatch1[15:0]`。 |
| `0x13A` | 读 | `PwmPeriodCountLatch1[15:0]`。 |
| `0x13B` | 读 | 当前 `PwmPeriodCount[15:0]`。 |
| `0x13C` | 读 | `MutiTurn_Latch`。 |
| `0x140` | 读 | `PwmAbsCountLatch2[15:0]`。 |
| `0x141` | 读 | `PwmPeriodCountLatch2[15:0]`。 |
| `0x142` | 读 | 当前 `PwmAbsCount` 接入 16 位读数据端口，只保留低 16 位。 |

两个 `PwmAbsCountLatch` 都是 17 位，但上述读映射只暴露低 16 位，`[16]` 未在这些条目中暴露；不可将其直接当作完整 17 位有符号数。位置、多圈及捕获结果分多次读取，RTL 未提供跨地址的原子快照或事件序号；读取期间发生更新可能得到不同时间的数据。

依据：[WriteReg3.v](../../../E530/Venus_Servo_FPGA/src/McuInterface/RWReg/WriteReg3.v)、[ReadReg.v](../../../E530/Venus_Servo_FPGA/src/McuInterface/RWReg/ReadReg.v)、[McuInterface.v](../../../E530/Venus_Servo_FPGA/src/McuInterface/RWReg/McuInterface.v) 以及两个 EC 顶层的 `Data55`–`Data66` 连接。

## 7. 建议验证场景

原产品的模块目录未发现专用测试文件；以下为对原产品建议验证的场景，不代表已通过产品级验证。`FW_FPGA` 移植模块的测试结果另见第 13.5 节：

1. 复位和 `TPCtrlWord=0`，以及 1–6 各输入映射、非法值 7。
2. 两个通道的上升沿、下降沿、同源选择、输入切换及禁用时从高变低的捕获。
3. DI 采样与 `PwmDir` 变化同拍，检查捕获的是边沿前旧寄存器值。
4. `PwmPeriodCount` 从 `16'hFFFF` 回绕、`PwmAbsCount` 的差值及边界宽度。
5. 位置变化、位置不变但多圈数变化，以及复位后的首次位置变化。
6. MCU 连续读取期间发生捕获或位置更新，以及 17 位 PWM 数据在 16 位读口的截断。

## 8. 软件接口与调用链

软件将 FPGA 触发时间、编码器位置历史与 CiA 402 对象组合，计算并发布触发位置，而不是把 FPGA 的 `Position_Latch` 直接作为事件位置。

1. [DI.c](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/ControlComponents/Function/DI.c) 根据物理 DI 的功能配置生成 `u16TouchProbeIndex`，调用 `FPGA_vGetTouchProbeIndex` 更新软件命令缓存。
2. [FPGA_Update.c](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/FPGA/FPGA_Update.c) 在 `FPGA_vSlowUpdateOut` 中比较命令与旧缓存，变化时写入 `FPGA_CMD->TouchProbeIndex`；该写入位于交替执行的慢更新分支中，且要求 FPGA 处于运行状态。
3. `FPGA_vFastUpdateIn` 读取 FPGA 的 DI 状态、单圈位置、位置历史、两路 PWM 锁存值和当前计数，存入 `tFbkInfo`。
4. [PROC_Handler.c](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/ControlProcesses/PROC_Handler.c) 中依次调用反馈读取、DI 处理和 `AXIS_vRun`；后者经 [CIA402_Axis.c](../../../E530/Venus_Servo_SW/Application/Common/Source/EtherCAT/CIA402/CIA402_Axis.c) 与 [CIA402_ModeCommon.c](../../../E530/Venus_Servo_SW/Application/Common/Source/EtherCAT/CIA402/CIA402_ModeCommon.c) 更新当前位置并调用 `TP_vRun`。
5. [CIA402_Tp.c](../../../E530/Venus_Servo_SW/Application/Common/Source/EtherCAT/CIA402/CIA402_Tp.c) 对两个通道分别运行状态机，按功能字选择触发源和边沿，必要时利用 FPGA 时间信息和位置历史进行补偿，再写入 CiA 402 对象。

上述是源码调用关系，不表示一次读取中的多个 FPGA 寄存器具有硬件原子性，也不表示功能选择写入与软件使能在同一时刻生效。

### 8.1 DI 功能到 FPGA 通道

在 EC 条件下有 6 个物理 DI。每次处理物理 DI 时，软件先将选择字清零；当第 `i` 个输入配置为 `DI_FN_TP1` 时，按位或入 `i+1`，配置为 `DI_FN_TP2` 时按位或入 `(i+1)<<3`。默认配置表在 S、T、Remote 模式下将索引 4 和 5 分别配置为 TP1、TP2，对应默认选择字 `5 | (6 << 3) = 0x0035`；实际值取决于运行中的参数。见 [CFG_Dio.c](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/Configuration/CFG_Dio.c) 和 [CFG_Dio.h](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/Configuration/CFG_Dio.h)。

- 软件 DI 功能状态还经过可配置极性、物理输入强制及物理 / 虚拟输入优先级处理；FPGA 直接捕获所选 `DIFlt` 的双边沿，两者的边沿语义不一定相同。
- 代码也遍历虚拟 DI，并可能改变 `u16TouchProbeIndex` 临时变量，但写入 FPGA 命令缓存的调用发生在**物理 DI 处理结束时**；不能据此认为虚拟 DI 可配置为 FPGA 的物理触发输入。
- 多个物理 DI 配置为同一个 TP 功能时，选择值被按位或而不是仲裁。例如索引 2、3 对应的编码 `3 | 4 = 7`，会超出 FPGA 输入范围；当前路径未见对重复配置的检查。软件功能状态与硬件实际捕获输入也可能因此不一致。
- 强制物理 DI 时，软件记录对应的 force 标志；该状态或其上一拍缓存有效时，DI 事件直接使用当前位置，不使用 FPGA 时间补偿。虚拟 DI 触发同样不能假定存在对应的硬件事件时间戳。

### 8.2 软件地址与 FPGA 地址对照

[FPGA_Desc.h](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/FPGA/FPGA_Desc.h) 定义寄存器基址 `0x60000000`，16 位寄存器地址按 `base + 2 × (segment + offset)` 计算。按 EC 条件下 `uint16` 连续排列的结构体布局：

| 软件访问字段 | 软件字节地址 | 对应 RTL 译码 | 用途 |
| --- | --- | --- | --- |
| `FPGA_CMD->TouchProbeIndex` | `0x600001B0` | `0x0D8` | 写两路 DI 选择。 |
| `FPGA_FBK->u16PosLatchLsb/Msb` | `0x6000026E` / `0x60000270` | `0x137` / `0x138` | 组合为 `u32PosLatch`，用于位置历史。 |
| `u16PwmLatch1` / `u16PeriodLatch1` | `0x60000272` / `0x60000274` | `0x139` / `0x13A` | 通道 1 事件时间信息。 |
| `u16Period` / `u16MutiTurnLatch` | `0x60000276` / `0x60000278` | `0x13B` / `0x13C` | 当前方向变化计数 / 历史多圈数。 |
| `u16PwmLatch2` / `u16PeriodLatch2` | `0x60000280` / `0x60000282` | `0x140` / `0x141` | 通道 2 事件时间信息。 |
| `u16Pwm` | `0x60000284` | `0x142` | 当前 PWM 变换计数低 16 位。 |

地址对应依赖实际编译器结构体布局及 MCU 总线配置，应在目标固件和硬件上验证。软件读取 `u16MutiTurnLatch`，但所分析的 `TP_n64ProbePosCalc` 并不使用它，而是从单圈位置变化推算多圈增量。

**地址定义不一致：**同一头文件的独立宏 `FPGA_CMD_TOUCH_PROBE_INDEX` 使用偏移 `0x29`，计算得到 `0x600001B2` / 字地址 `0x0D9`；该地址在当前 RTL 中是 `DoPsoOczCfgWord`，而不是 `TouchProbeIndex`。当前 TouchProbe 更新路径使用结构体字段，其偏移为 `0x28`、对应 `0x0D8`；在本仓库 C / H 文件中未找到该独立宏的使用。不能将宏与实际字段视为等价接口；应核查发布版本及目标 ABI，避免其他代码使用该宏误写相邻寄存器。

## 9. EtherCAT / CiA 402 接口

[COE_DevObj.c](../../../E530/Venus_Servo_SW/Application/Common/Source/EtherCAT/COE/COE_DevObj.c) 将以下对象声明为变量对象，初始化及 `TP_vInit` 均将其清零：

| 对象 | 类型 | 访问 / PDO 映射属性 | 软件含义 |
| --- | --- | --- | --- |
| `0x60B8` | `UNSIGNED16` | 读写，可映射 RxPDO | 两通道功能控制。 |
| `0x60B9` | `UNSIGNED16` | 只读，可映射 TxPDO | 两通道使能及已存储状态。 |
| `0x60BA` / `0x60BB` | `INTEGER32` | 只读，可映射 TxPDO | 通道 1 正沿 / 负沿位置。 |
| `0x60BC` / `0x60BD` | `INTEGER32` | 只读，可映射 TxPDO | 通道 2 正沿 / 负沿位置。 |

“可映射”是对象属性，不保证实际工程的 PDO 配置已经包含这些对象。结果采用位置用户单位，经过齿轮换算和位置范围处理，不能直接当作 FPGA 原始编码器计数。

### 9.1 功能字 `0x60B8`

源码以字节 0 / 1 分别访问通道 1 / 2 的位域；下表按目标端小端字节布局及该编译器位域布局解释，实际移植时需核查 ABI。见 [CIA402_Tp.h](../../../E530/Venus_Servo_SW/Application/Common/Source/EtherCAT/CIA402/CIA402_Tp.h)。

| 通道 1 位 | 通道 2 位 | 字段 | 代码行为 |
| --- | --- | --- | --- |
| 0 | 8 | `bSwitch` | 使能请求；置 0 用于退出 / 重新准备。 |
| 1 | 9 | `bEvent` | 0：一次事件后进入 IDLE；1：持续处理事件。 |
| 2 | 10 | `bTriggerSource` | 0：DI 功能状态；1：编码器 Z / index 状态。 |
| 3 | 11 | 保留 | 此状态机未使用。 |
| 4 | 12 | `bPosEdgeSample` | 允许正沿采样。 |
| 5 | 13 | `bNegEdgeSample` | 允许负沿采样；当前代码只对 DI 源处理负沿。 |
| 6–7 | 14–15 | 不支持 | 当前状态机未使用。 |

使能从 DISABLE 转到 ENABLE 时缓存边沿、事件模式、触发源，并将当前输入作为上一次状态；使能期间修改这些字段不会立即重新缓存。单次模式捕获后进入 IDLE，即使功能位仍为 1 也不继续捕获；须先写 0 返回 DISABLE，再写 1 重新使能。初始化状态也是 IDLE，因此首次使能前需要状态机先看到功能位为 0。

### 9.2 状态字 `0x60B9`

| 通道 1 位 | 通道 2 位 | 字段 | 代码行为 |
| --- | --- | --- | --- |
| 0 | 8 | `bSwitch` | 软件进入 ENABLE 时置 1；功能关闭后清 0。单次事件进入 IDLE 不立即清除。 |
| 1 | 9 | `bPosStored` | 正沿事件后置位或翻转。 |
| 2 | 10 | `bNegStored` | 负沿事件后置位或翻转。 |
| 3–7 | 11–15 | 保留 / 不支持 | 当前状态机未赋予其他语义。 |

`TouchProbeFlipControl` 为 0 时事件将对应 stored 位置 1；非 0 时每次事件翻转对应位。因此翻转模式下 0 也可能代表一次新事件后的状态，不能简单当作“未捕获”。关闭功能时状态位清零，但位置对象不会因此清零。该参数及上升 / 下降沿延迟参数通过 [DI_Instance.c](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/ControlComponents/Function/DI_Instance.c) 暴露；`E530_EC` 的面板映射分别列为 7.72、9.46、9.47，见 [PanelParameterList.h](../../../E530/Venus_Servo_SW/Application/E530_EC_Firmware/Include/PanelParameterList.h)。

## 10. 软件位置计算与限制

### 10.1 DI 触发与补偿

`TP_vRun` 每次先将 `u32PosLatch` 和当前 `u32EncSinglePos` 加入四点环形缓冲区，根据单圈变化和编码器分辨率推算多圈变化。检测到已使能的 DI 逻辑边沿后：

1. 根据通道读取相应 `u16PeriodLatch`、`u16PwmLatch`，与当前 `u16Period`、`u16Pwm` 计算时间差；16 位方向计数差的回绕修正代码使用常量 `PWM_PERIOD_MAX=65535`。
2. 使用四点位置历史拟合位置变化，结合时间差、编码器通信延迟和硬件延迟计算位置补偿。`DATA_TRANSFER_TM` 固定为 7500，注释将其对应为 62.5 μs；上升沿硬件延迟为 `校正参数1 × 120 / 40 + 611`，下降沿为 `校正参数2 × 120 / 40 + 5148`，均按代码的整数运算。
3. 将补偿换算为用户位置，叠加 `sPositionActualValue` 并进行位置范围处理，分别写正沿或负沿对象；强制 DI 时跳过该补偿。

拟合使用固定的 `7500`，而头文件还分别定义 EC / EC 400 的 `PWM_PERIOD` 为 7500 / 10000；是否与两个产品实际采样时序匹配，须结合固件、FPGA 配置和实测确认。四点历史初始化为零，代码中未看到历史有效点数校验；启动初期的结果应通过测试确认。

### 10.2 Z / index 触发

Z 源不使用两路 FPGA DI 时间戳：软件通过 `ENC_bTPPosLatched` 获取编码器锁存标志，在正沿路径按当前位置距离单圈零点的偏差计算补偿，写入对应正沿对象。编码器侧 `ENC_Index_Latch` 以单圈位置跳变超过半圈检测 index，并在事件后重置、重新使能相关标志；这与直接读取物理 Z 输入或 `TouchProbeTop` 的 DI 事件不是同一条路径。见 [ENC.c](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/ControlComponents/Function/ENC.c) 和 [ENC.h](../../../E530/Venus_Servo_SW/Application/Common/Source/MotorControl/ControlComponents/Function/ENC.h)。

### 10.3 软件与硬件边界

- 软件通过周期性 DI 状态变化识别事件；两次处理之间发生的多个变化可能不可区分，而 FPGA 两个锁存寄存器也只保留各自最新一次双边沿时间。若软件与硬件检测到的事件并非同一次，位置补偿可能使用不匹配的时间信息。
- FPGA 结果只有低 16 位进入软件的 `uint16` 字段；软件无法从这些读口恢复原始 `PwmAbsCount[16]`。
- 软件存在单次 / 连续模式、正负沿选择及状态位；这些是软件功能，不代表 FPGA 端提供独立配置或事件队列。
- 需结合实际控制周期、DI 滤波和极性、强制 / 虚拟输入、编码器通信延迟以及总线访问时序，在目标产品上验证捕获一致性和精度。

## 11. 风险评估

以下优先级是针对捕获正确性与可诊断性的工程建议，不是已完成的产品安全等级评估。**已确认**表示可由所分析的源码直接推出；**待验证**表示影响取决于运行时序、配置或硬件条件。实际允许误差、最大事件速率和产品使用场景尚未确定。

| 优先级 | 风险 | 现状与可能影响 | 判定 |
| --- | --- | --- | --- |
| P0 | 事件丢失或错配 | FPGA 每通道只有一组双边沿结果，无事件序号、边沿类型、有效位或溢出标志；软件另行轮询 DI 变化。当两次读取之间发生多次变化，或者另一个边沿覆盖锁存值时，软件可能漏事件或将逻辑边沿与另一事件的时间配对。 | 覆盖机制已确认；触发概率和影响待实测。 |
| P0 | 多寄存器结果撕裂 | DI、事件计数、当前计数和位置由软件分开读取；读取期间寄存器可更新，无法证明属于同一时刻或事件。仅重新读取某个值不能保证其他字段属于同一快照。 | 缺少统一快照已确认；实际发生条件待实测。 |
| P0 | 计数器回绕修正差一 | 16 位 RTL 计数按 65536 回绕，而软件用 65535 修正差值。跨回绕时误差可达一个方向变化计数；算法随后将该差值乘以 `DATA_TRANSFER_TM`。 | 代码行为及下述算例已确认；最终位置误差待验证。 |
| P1 | 位置历史缺少新鲜度 / 有效性 | FPGA 只在位置变化时更新上一位置；软件每次都把这个旧值和当前值当作相邻、等间隔的新样本，且未检查历史填充完成。停止、低速、通信丢帧及初始化时可能引入虚假速度或位置补偿。 | 缓存和采样方式已确认；实际位置误差待实测。 |
| P1 | 时间模型与实际时序不一致 | 软件固定用 7500 作为相邻样本及方向计数差的时间系数；FPGA 计数器实际统计方向翻转。不同 PWM / 编码器配置、任务抖动、数据更新节拍或方向异常可能使换算偏离真实时间。 | 固定系数和计数含义已确认；各产品的匹配程度待验证。 |
| P1 | 软件与 FPGA 的触发语义不同 | 软件按 DI 功能状态及配置极性判断正 / 负沿，FPGA 按 `DIFlt` 的物理状态双边沿捕获。极性反转时，软件逻辑正沿可能对应另一物理边沿；其上升 / 下降延迟参数是否仍适用需要校准。强制 / 虚拟 DI 也不必然具有匹配的 FPGA 时间戳。 | 处理路径不同已确认；误差大小待验证。 |
| P1 | 通道配置与使能不同步 | 软件先处理配置及状态，FPGA 选择字通过慢更新写入；配置切换本身也可能产生 FPGA 边沿。重复分配通过按位或编码，可能形成非法选择值 7。 | 缺少配置生效握手及重复配置处理已确认；实际错配窗口待测。 |
| P1 | 地址宏与实际结构体不一致 | 第 8.2 节的独立宏指向 `0x0D9`，实际使用字段对应 `0x0D8`；误用宏可能写到相邻 PSO 配置。当前 TouchProbe 路径使用结构体，不能据此认定当前路径已经写错。 | 定义不一致已确认；部署版本及 ABI 待核对。 |
| P1 | 宽度和有符号语义不完整 | PWM 结果在 FPGA 为 17 位有符号值，当前软件读口只有 16 位。若有效运行范围需要第 16 位，则无法恢复原值；还需核查计算、转换及溢出边界。 | 截断已确认；实际工作范围是否触及该位待验证。 |
| P2 | Z / index 路径与资源共享 | Z 事件通过单圈位置跨半圈推断，而不是直接取得物理 Z 时间戳；TP 与回零使用同一编码器锁存结构。切换、并发启用或位置采样异常时的相互影响需要验证。 | 共享状态和推断方式已确认；具体干扰条件待验证。 |
| P2 | 状态与可移植性 | 单次模式必须先关闭再重新使能；翻转模式下 stored 位为 0 也可能代表一次新事件。对象字节及 C 位域的布局依赖目标 ABI；上位机若只按位值判断“新事件”，可能漏判。 | 状态机和位域实现已确认；互操作性待验证。 |

### 11.1 两个可复现的边界分析

**方向变化计数回绕：**假设事件计数为 `0`、当前计数为 `65535`。软件先得到 `-65535`，再加 `PWM_PERIOD_MAX=65535`，结果为 `0`；以模 `65536` 的最短有符号差解释，结果应为 `+1`。反向例子 `65535 - 0` 同理得到 `0`，而模差为 `-1`。该结论假定实际事件与当前计数的间距小于半个计数空间；恰好半圈及更久的事件需要另行定义，不能仅凭 16 位差值判断。

**位置停止后的旧样本：**假设一次位置更新从 90 到 100，之后位置稳定不变，且中间无其他更新。RTL 的 `Position_Latch` 保持 90，当前 `Position` 保持 100；软件两次处理可能将 `90, 100, 90, 100` 加入四点历史并按等间隔拟合。由于样本交替而不是真实的连续位置时间序列，拟合斜率不为零，即使后续真实位置已静止也可能计算出非零补偿。这是源码条件下的分析示例，不代表已在产品上复现。

## 12. 优化方向与实施顺序

### 12.1 第一阶段：低侵入风险控制

在不改变现有 CiA 402 对象含义或 FPGA 读写协议的前提下，优先完成：

1. 修正计数差的模数为 `2^16`，明确允许的最大事件年龄及半圈歧义；对过期或无法判定的时间差返回明确错误，避免生成看似有效的补偿。增加回绕前后、半圈边界及正反方向测试。
2. 在参数配置处校验每个 TP 最多绑定一个合法物理 DI；重复、越界或与虚拟 / 强制模式不兼容时，明确拒绝或报告，不将非法选择写入 FPGA。
3. 统一寄存器定义来源；按目标编译配置对关键结构体字段使用 `offsetof` / 编译期检查，并将软件地址表与 RTL 译码进行自动对照。独立宏的修正需评估所有使用方及实际版本，不直接改变现有已部署接口。
4. 为历史数据增加初始化、重置和有效性管理；在无法证明位置样本是新数据或历史有效时，不使用该历史生成补偿，并提供可观测的无效原因。仅增加填充计数不能解决旧位置反复当作新样本的问题。
5. 明确实际编译配置下的时钟、PWM 方向变化率、编码器更新率、任务调度、输入滤波及延迟单位；用实测值校验 7500 和两组延迟参数。软件逻辑边沿与物理边沿的对应关系应纳入校准。

第一阶段可以降低部分风险，但**无法仅靠软件补丁保证**当前单槽 FPGA 设计在多事件及并发读取时无丢失或无错配。

### 12.2 第二阶段：建立可配对的硬件事件接口

建议在兼容现有寄存器的前提下设计新版本接口，而不是静默改变旧寄存器的含义：

- 每条事件记录至少包含通道、实际边沿、事件序号、完整时间戳和有效状态；若捕获位置，也应标明其采样时刻、来源和有效性。若编码器位置来自异步或较低速采样，不能把“最近位置”直接宣称为物理触发瞬时位置。
- 将同一事件记录作为整体快照读取，明确锁存、读取、确认及出队次序；读取过程中记录保持稳定，新事件不能修改正在读取的记录。定义复位、计数器回绕、同时入队和确认竞争的行为。
- 按业务允许的突发量和 MCU 最长不可服务时间配置队列深度；支持满队列策略、溢出计数 / 标志和显式告警，不静默覆盖。容量估算需覆盖最坏突发及服务延迟，长期消费速率也必须高于事件到达速率。
- 以硬件事件序号及边沿信息驱动软件状态机和位置计算，不再仅凭轮询 DI 电平推断对应哪一次 FPGA 事件。配置生效应有版本或确认信息，切换时明确丢弃 / 处理旧事件并初始化边沿基准。
- 对编码器数据增加采样有效标志和实际采样时间；只将新鲜、同一时间基准的数据用于插值。必要时提供完整位置、多圈及 PWM 位宽，并明确符号扩展和单位。
- 通过接口版本或能力寄存器协商新旧 FPGA / 软件组合；保留旧模式兼容性及明确的降级提示。改动 CiA 402 行为前应验证现有主站配置与协议一致性。

### 12.3 验证与验收建议

先由产品需求确定最大事件速率、允许漏报数、最大延迟和位置误差，再以 FPGA 仿真、软件单元 / 集成测试和板级信号源分别验证：

| 验证项 | 方法与通过条件 |
| --- | --- |
| 回绕及位宽 | 覆盖 `0 / 65535` 双向回绕、半圈歧义、17 位数据边界；可判定范围内差值与模 `65536` 参考模型一致，超范围有明确处理。 |
| 快速双边沿 / 突发 | 两通道同时输入、相反边沿及配置切换；在规定输入速率和最大服务延迟内，事件数量、顺序、边沿和时间戳与参考信号一致。超出容量时必须报告溢出，不可静默宣称成功。 |
| 读取竞争 | 在每个寄存器读取间隙注入新事件；新接口返回的每条记录必须整体来自同一事件，重复读和确认竞争符合约定。旧接口测试应记录并暴露其限制。 |
| 历史和启动 | 测试静止、90→100 后停止、低速、正反转、跨圈、重复样本、复位及通信丢帧；无有效历史时不得报告有效补偿，稳定静止条件下的误差应满足产品设定限值。 |
| 极性与来源 | 比较高 / 低有效、两种物理边沿、强制和虚拟 DI、Z / index 与回零并发；确认状态、补偿选择和不支持场景的诊断符合接口约定。 |
| 定时与精度 | 对 Mercury / Jupiter 的实际 PWM、编码器及任务配置，以外部参考测量触发到记录的延迟、抖动和不同速度下的位置误差；对照产品限值，并检查 FIFO 高水位和最坏服务延迟。 |
| 兼容与布局 | 对各目标编译配置验证结构体偏移、寄存器地址、PDO 映射及新旧版本组合；不匹配时应明确阻止启用或提示降级。 |

本节为基于当前源码的风险分析和建议，除第 11.1 节的计数差算例外，尚未通过仿真、目标固件或板级测试验证。

## 13. 向 FW_FPGA 移植的过程与接口设计

### 13.1 移植目标和范围

本次按 `FW_FPGA` 的 [FPGA 开发约束](../../../FPGA/FW_FPGA/.github/instructions/FPGA-develop.instructions.md)和 [Verilog 编码规范](../../../FPGA/FW_FPGA/doc/verilog编码规范.md)，将原 TouchProbe 移植为独立模块，重新命名接口，**暂不改变原功能和时序**。

选择独立模块而暂不集成的原因是：目标设计规格将探针描述为触发时锁存编码器位置，而原 RTL 捕获的是 PWM 时间信息，位置输出是与触发无关的历史缓存；目标工程中的对应 PWM 信号源和系统连接还需确定。强行按新功能解释旧输出，或直接接入板级和 MCU 寄存器，均无法保证原行为不变。

本阶段未接入顶层、工程文件、引脚或 MCU 寄存器，未改变 CiA 402 或软件接口。以下文件为当前移植交付：

| 文件 | 作用 |
| --- | --- |
| [touch_probe.v](../../../FPGA/FW_FPGA/src/module/touch_probe.v) | 顶层接口、DI 选择、PWM 计数及位置历史。 |
| [touch_probe_latch.v](../../../FPGA/FW_FPGA/src/module/touch_probe_latch.v) | 独立的双通道边沿检测和 PWM 时间锁存子模块。 |
| [touch_probe_tb.v](../../../FPGA/FW_FPGA/tb/unit/touch_probe/touch_probe_tb.v) | 复位、边界、边沿捕获及随机输入测试。 |
| [touch_probe_sim.do](../../../FPGA/FW_FPGA/tb/unit/touch_probe/touch_probe_sim.do)、[touch_probe_sim.bat](../../../FPGA/FW_FPGA/tb/unit/touch_probe/touch_probe_sim.bat) | Questa / ModelSim 测试入口，脚本先编译子模块。 |
| [sources.f](../../../FPGA/FW_FPGA/script/verilator_lint/sources.f) | 登记顶层和子模块供 lint 使用。 |
| [FPGA design spec.docx](<../../../FPGA/FW_FPGA/doc/FPGA design spec.docx>) | 第 5.20 节记录当前独立模块及使用约束。 |

最初实现将锁存逻辑合并在顶层；经评估，为便于与原设计对照、单独测试和后续维护，已重新拆分为独立的 `touch_probe_latch`。拆分不改变顶层外部接口和捕获时序。

### 13.2 当前接口映射

| 原接口 | `FW_FPGA` 接口 | 说明 |
| --- | --- | --- |
| 参数 `N` | `POS_WIDTH` | 默认均为 20。 |
| `Clk`、`nReset` | `i_clk`、`i_reset_n` | 上升沿时钟、低有效异步复位。 |
| `TPCtrlWord[2:0]`、`TPCtrlWord[5:3]` | `i_tp_sel1[2:0]`、`i_tp_sel2[2:0]` | 将原控制字拆成两路选择；原高 10 位未使用。 |
| `DiStatus` | `i_di_sta[5:0]` | 选择值 0 禁用，1～6 对应输入 0～5；7 越界，仿真可能产生未知值。 |
| `PwmDir`、`Pwm_Count`、`PwmPeriod` | `i_pwm_dir`、`i_pwm_count`、`i_pwm_period` | 方向、17 位有符号计数、16 位周期。 |
| `Position`、`MutiTurn` | `i_position`、`i_multiturn` | 单圈位置和 16 位多圈数。 |
| `Position_Latch`、`MutiTurn_Latch` | `o_position_prev`、`o_multiturn_prev` | 历史缓存输出，不是事件位置快照。 |
| `PwmAbsCountLatch1/2` | `o_tp_pwm_count1/2` | 两路 17 位有符号捕获值。 |
| `PwmPeriodCountLatch1/2` | `o_tp_period_count1/2` | 两路 16 位方向变化计数捕获值。 |
| `PwmPeriodCount`、`PwmAbsCount` | `o_pwm_period_count`、`o_pwm_abs_count` | 当前 16 位方向变化计数和 17 位有符号 PWM 计数。 |

子模块输入为两路已寄存触发信号和当前 PWM 时间数据，输出为两路捕获值。接口按 `i_` / `o_`、小写下划线和低有效后缀命名；顶层将子模块驱动的输出声明为 `wire`，不改变端口数据的位宽或外部时序。

### 13.3 保留的行为及限制

- 两个通道分别检测上升沿和下降沿；选定输入在第 `k` 拍采样，下一拍锁存此前寄存的 PWM 计数和方向变化计数。
- 方向变化计数按 16 位回绕；PWM 差值保留 17 位结果。两个通道的新边沿会覆盖各自旧结果。
- 位置历史只在 `i_position` 变化时更新，多圈数单独变化不更新历史；位置输出并非对应某次触发的快照。
- 不增加同步拍，所有输入必须已满足 `i_clk` 域的同步及多位数据一致性要求；配置切换或禁用仍可能产生边沿。
- 不提供事件 `valid`、确认、边沿类型、溢出标志或 FIFO。选择值 7 的越界行为也未改变。

这些是有意保留的原行为，并不表示其满足第 12 节建议的事件可靠性要求。

### 13.4 与目标规范的关系

当前模块采用目标仓库的文件 / 模块命名、端口前缀、参数命名及 Verilog-2001 时序写法，并保留独立子模块。但尚不能认定为完全符合最终设计规范：

- 编码规范建议提供相应的 `valid`、`ready/busy` 或 `start/done`；本次为保持功能，没有增加这些接口。
- 规范要求处理异步输入；当前只规定上游提供同步输入，实际接入时仍须完成 CDC 和多位数据一致性设计。
- 原规格中的触发位置锁存与当前 PWM 时间捕获语义不同；第 5.20 节描述的是当前实现，并不意味着已经实现目标位置捕获功能。
- 子模块头部尚缺规范要求的版本和修改日期，个别端口对齐也有细微差异。
- 工程级集成、资源占用、时序约束及板级精度尚未验证。

### 13.5 本次验证记录

以下为独立移植模块的验证，不等同于原产品或目标板级验证：

| 验证 | 结果及范围 |
| --- | --- |
| Icarus Verilog 单元测试 | 拆分子模块后，`POS_WIDTH=20` 和 `23` 均通过复位、边界和 65536 次方向切换回绕、双通道双边沿、异步复位及随机测试。 |
| 原顶层差分仿真 | 拆分之前的合并实现与原 `TouchProbeTop` 比较：位置宽度 20、23 各运行 80000 拍，逐拍比较输出，包含选择值 0～7、随机输入和异步复位。结果一致；该记录不代表拆分后的完整顶层又进行了相同的差分测试。 |
| 原锁存子模块差分仿真 | 拆分后的独立 `touch_probe_latch` 与原 `TouchProbeLatch` 比较 20000 拍，包含随机输入、未知触发值和异步复位；输出一致。 |
| 静态检查 | 使用会话内隔离的 Verilator 分别检查顶层层级和子模块，通过；顶层及子模块通过 Verilog-2001 编译检查。 |
| Questa / ModelSim | 执行测试入口时因许可证环境无效而无法启动，未完成该仿真器的验证；仓库脚本指定的 Verilator 路径也未安装工具。 |

上述随机及差分测试不是形式化证明；测试中的临时工具与差分测试文件未加入仓库。

### 13.6 后续接口方案：事件记录

以下为**待确认的重构建议，而非当前 RTL 已实现的接口**。建议将捕获结果设计为两路相互独立的事件记录，位宽和输入数量参数化：

| 类别 | 建议接口 | 语义 |
| --- | --- | --- |
| 时钟复位 | `i_clk`、`i_rst_n` | 统一时钟域及低有效复位。 |
| 输入和选择 | `i_di_sta[DI_NUM-1:0]`、`i_tp_sel1/2` | 输入已同步、已滤波；选择值 0 禁用，1～`DI_NUM` 选择输入。 |
| 控制 | `i_tp_arm[1:0]`、`i_tp_rise_en[1:0]`、`i_tp_fall_en[1:0]` | 每通道使能及正 / 负沿选择。 |
| 位置输入 | `i_position`、`i_multiturn`、`i_pos_valid` | 输入一组一致的位置样本及其更新标志。 |
| 时间输入 | `i_timestamp`、`i_pos_sample_time`、`i_pos_time_valid` | 事件与位置采样时间使用共同时间基准；采样时间未知时显式标记无效。 |
| 输出握手 | `o_cap_valid[1:0]`、`i_cap_ready[1:0]` | 每通道独立握手，未消费时整条记录保持稳定。 |
| 事件数据 | 每通道位置、多圈、事件时间、位置采样时间、边沿及有效标志 | 字段属于同一次事件；事件序号可进一步用于追踪和检测丢失。 |
| 异常 | `o_cap_overflow[1:0]`、`i_cap_overflow_clear[1:0]` | 记录无法保存的新事件，溢出置位与清除同拍时建议置位优先。 |

[digio_interface.v](../../../FPGA/FW_FPGA/src/module/digio_interface.v) 默认支持 8 路 DI。如果采用“0 禁用、1～`DI_NUM` 选择”的编码，8 路输入至少需要 4 位选择字段；当前 3 位字段不能直接表达该范围。

建议先考虑每通道一个待消费槽：`valid=1` 且 `ready=0` 时不得覆盖原记录；消费和新事件同拍时可保存新事件；槽满而未消费时的新事件置溢出标志。物理事件不能被 `ready` 反压，**单槽不保证无丢失**；如产品要求无丢失，需根据最大突发量、最长服务延迟及长期吞吐能力确定 FIFO 深度和满队列策略。

配置建议在通道未使能时修改，重新使能时先建立当前输入基准，避免输入切换或初始高电平被误判为边沿。使能状态变化与尚未消费记录的关系、单次 / 连续模式及配置确认机制仍需定义。

位置记录应标识为**最近一次有效样本**，不能直接宣称为物理触发瞬时位置。[senc_resolver.v](../../../FPGA/FW_FPGA/src/module/senc_resolver.v) 提供位置和完成信号，可作为对接参考；是否能提供真实采样时刻、共同时间基准和足够精度仍待确认。建议当位置更新与事件同拍时，捕获该拍之前已保存的位置样本，并明确时间戳单位、宽度、回绕及跨时钟处理。

为避免静默改变旧输出的含义，建议将当前实现作为旧接口兼容层，新事件接口另行版本化；是否保留旧 PWM 结果、旧寄存器及软件兼容方式需结合实际系统决定。最终接口还需确认最大事件速率、允许丢失量、位置误差、时间基准、单次模式、FIFO 深度和 MCU 原子读取方式。

## 14. Σ-7 外部锁存设计参考

> 内部参考资料：Σ-7 关联架构文档标注为社外秘，本文使用及分发须遵循原项目要求。

本节基于 Σ-7 本地源码快照的静态分析，重点追踪外部信号锁存和 M3 运动控制路径。这些功能可为 TouchProbe 提供设计参考，但尚不能认定与当前 TouchProbe 的协议、硬件或功能完全等价，也不代表所有产品变体。相关硬件实现、产品配置及文档版本尚未完整核实，未进行构建、仿真或板级验证。

### 14.1 已核实的设计与处理链

| 阶段 | 源码中可确认的行为 |
| --- | --- |
| 输入配置 | [LpxInitLatchSignal][sigma-init] 将三个外部锁存选择组装成参数；在 `CSW_SVCF_FBLATCH` 启用时调用驱动初始化。驱动根据配置关联 SI4～SI6 的高 / 低电平选择、状态位及相应时间和位置寄存器，并检查重复使用同一输入的配置；失败时初始化代码上报参数错误，见 [SHalDrv_InitLatchSignal][sigma-latch-init]。仅凭配置名称不能确定硬件实际触发边沿。 |
| 硬件结果读取 | [SHalDrv_ReadLatchPosition][sigma-latch-read] 对已启用的外部锁存读取完成状态、锁存时间和锁存位置；[IntScanB.c][sigma-scan] 在相关编译选项启用时调用该接口，并根据配置选择反馈编码器或电机编码器接口。 |
| 请求和完成 | M3 的 [MtcReqLatch][sigma-request] 检查信号占用、翻转请求位并设置监视来源；[LpxLatchRequestGet][sigma-base-request] 根据请求位变化建立内部请求。运动控制侧在监视选择匹配后，结合请求、响应与完成状态判断结果，见 [MtcInputData 和 mtcCheckEachLatchComp][sigma-complete]。 |
| 位置处理 | [PosMngLatchNetFbkPos][sigma-position-manager] 在外部锁存完成后，结合当前位置、方向和电子齿轮处理锁存位置；[PsnMakeLpos][sigma-position] 将锁存计数换算到应用坐标，并根据范围判断是否更新当前和上次锁存位置。 |
| 结果读取 | M3 路径通过监视选择读取锁存位置，并提供两路应用层位置监视值，见 [监视选择表][sigma-monitor-select] 和 [MciGetM3StdMonitorData][sigma-monitor]。 |

该链体现的是**配置、硬件捕获、状态传递和应用位置处理分层**，并不能仅由固件读取代码证明硬件的锁存时序或读取原子性。

### 14.2 与当前移植的差异

| 项目 | Σ-7 已核实路径 | 当前 `FW_FPGA` 移植 |
| --- | --- | --- |
| 捕获数据 | 驱动读取硬件提供的锁存时间和位置。 | 每路捕获 PWM 计数及方向变化计数。 |
| 位置 | 锁存位置参与后续坐标处理。 | `o_position_prev` / `o_multiturn_prev` 是与触发无关的历史缓存，并非事件位置。 |
| 状态 | 固件路径包含请求、响应和完成状态。 | 无事件有效、确认或溢出接口，新事件覆盖旧值。 |
| 通道和输入 | 驱动初始化处理三个外部锁存选择，M3 运动控制使用两路锁存管理；实际能力受配置及硬件约束。 | 两路捕获，当前六路 DI 输入，两个通道可以选择同一输入。 |
| 位置处理 | 软件负责位置换算、范围判断及监视输出。 | 当前独立模块未接入 MCU、坐标换算或上层协议。 |

两者的时间值、位置来源、触发语义和通道映射不同，不应把 Σ-7 寄存器定义直接当作目标接口。

### 14.3 对后续重构的建议

以下均为**待确认建议，并非当前 RTL 已实现的功能**；与第 13.6 节的事件记录方案配套：

1. **保留兼容与独立子模块。** 保持当前 `touch_probe_latch` 独立，现阶段不改变原行为；后续新建或版本化事件接口和必要的兼容层，不把现有历史位置输出重新解释为触发位置。
2. **明确事件生命周期。** 每路定义使能、来源及上升 / 下降沿配置，提供捕获有效、消费 / 清除和溢出状态；未消费时整条事件记录保持稳定。建议记录事件时间、位置样本和样本有效性，并定义消费与新事件同拍的处理。
3. **按事件吞吐确定缓存。** 单槽无法反压物理事件，不保证无丢失；若要求无丢失，应依据最大突发量、最长读取延迟和长期吞吐能力设计 FIFO 深度及满时策略。
4. **核实位置来源与精度。** 若对接 [senc_resolver.v](../../../FPGA/FW_FPGA/src/module/senc_resolver.v)，应先验证位置更新、完成信号及多圈数据的一致性，并确定样本时间和事件时间的共同基准。无法证明触发瞬时位置时，结果只能标识为最近有效样本。
5. **检查配置和资源冲突。** 参数化 DI 数量及选择位宽；如果 0 表示禁用、1～8 对应 8 路 DI，至少需要 4 位选择字段。非法选择须明确报错或状态提示；是否允许两通道使用同一物理输入由目标产品决定，不必照搬 Σ-7 的限制。
6. **分离硬件和软件职责。** FPGA 负责捕获及状态，坐标换算、电子齿轮和位置范围判断优先放在软件层；统一定义计数单位、方向、回绕、时间基准、跨时钟一致性和 MCU 原子读取方式。
7. **显式传递失败。** 不直接复制 Σ-7 的所有错误处理：[MciRequestMdlLatch][sigma-api] 调用 `MtcReqLatch` 时未使用其返回值，而后者可能报告信号冲突；新接口应明确向调用方报告配置冲突和请求失败。

### 14.4 待验证边界

- Σ-7 的硬件实际触发边沿、锁存时间单位和基准、完成状态清除方式，以及时间 / 位置寄存器读取的原子性，不能仅凭所查固件推断。
- Σ-7 资料、源码快照、实际产品变体和编译选项的对应关系尚未确认；外部锁存与目标产品 TouchProbe 的协议语义也需单独核对。
- 目标系统的 CDC、滤波延迟、位置样本年龄、捕获精度、事件速率和软件最坏服务延迟均需在选定配置后验证；不得以 Σ-7 存在锁存位置寄存器推定 `FW_FPGA` 已具备相同精度。

[sigma-init]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/Config/IniPrmCalc.c#L4040
[sigma-latch-init]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Driver/JL086/UDL/Servo/JL086ServoIpHw.c#L1007
[sigma-latch-read]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Driver/JL086/UDL/Servo/JL086ServoIpHw.h#L837
[sigma-scan]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/ScanB/IntScanB.c#L559
[sigma-request]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/Motion/MtCtrl.c#L274
[sigma-base-request]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/BaseControls/BaseControls.c#L122
[sigma-complete]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/Motion/MtCtrl.c#L218
[sigma-position-manager]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/BaseControls/PosManager.c#L456
[sigma-position]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/Motion/Position.c#L343
[sigma-monitor-select]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/Motion/MtCtrl.c#L115
[sigma-monitor]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/Motion/MtApi.c#L1718
[sigma-api]: ../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/Motion/MtApi.c#L1469
