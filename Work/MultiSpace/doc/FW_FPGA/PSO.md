# PSO 模块功能、接口与移植报告

## PSO 基础入门

> [!tip] 先记住一句话
> PSO（Position Switching Output，位置开关输出）是：FPGA 持续比较编码器位置与
> 目标位置，当运动位置沿指定方向穿过目标时，自动生成一次数字输出脉冲。

### 为什么需要 PSO

伺服系统中的“到位输出”往往要求与编码器位置同步，而不是与 MCU 读取周期同步。
如果由软件轮询位置并修改数字输出，则实际输出时间会受到通信、任务调度和控制周期的
影响。

假设轴速度为 $v$，软件检测位置的延迟为 $\Delta t$，则附加的位置误差约为：

$$
\Delta p = v \times \Delta t
$$

例如位置变化速度为 $100000$ count/s、软件延迟为 $100$ μs，则误差约为：

```text
100000 count/s × 0.0001 s = 10 count
```

PSO 将比较和输出过程放在 FPGA 中，使输出时刻由硬件时钟和编码器位置决定。

### PSO 处理链

PSO 的基本处理链如下：

```text
串行编码器
    |
    v
周期位置更新 + 更新有效信号
    |
    +----> 单圈位置
    |
    +----> 单圈变化量
              |
              v
        位置插值与修正
              |
              v
        构造多圈位置
              |
              v
目标位置比较 + 方向判断
              |
              v
      可配置宽度的输出脉冲
              |
              v
       数字输出选择矩阵
```

FPGA 负责位置估算、穿越判定和确定性的脉冲输出；MCU 负责配置目标位置、比较方向、
补偿参数和数字输出通道。

### 位置穿越与普通位置相等有什么区别

以下情况不能简单地只判断“当前位置等于目标位置”：

- 位置可能从目标的一侧直接跨到另一侧，中间没有恰好采到目标值。
- 编码器单圈位置会在最大值与零之间回绕。
- 正向和反向运动需要使用不同的触发条件。
- 插值得到的位置可能提前或滞后于原始编码器样本。

PSO 因此比较两个时刻的位置关系：

| 前一时刻 | 当前时刻 | 含义 |
| --- | --- | --- |
| 小于目标 | 大于或等于目标 | 正向穿过目标。 |
| 大于目标 | 小于或等于目标 | 反向穿过目标。 |
| 等于目标 | 等于目标 | 不应仅因保持静止而重复触发。 |

当目标恰好处于单圈边界时，需要同时比较多圈值和单圈位置，避免把一次正常跨零误判为
长距离反向运动。

### PSO 与 TouchProbe 的区别

PSO 和 [[TouchProbe]] 都与编码器位置有关，但触发方向相反：

| 功能 | 时间或触发输入 | 位置的作用 | 输出 |
| --- | --- | --- | --- |
| TouchProbe | 外部数字输入到达。 | 记录事件发生时的位置信息。 | 位置记录或锁存值。 |
| PSO | 编码器连续到达比较位置。 | 作为产生输出事件的触发条件。 | 数字输出脉冲或电平。 |

TouchProbe 回答“事件发生时轴在哪里”，PSO 回答“轴到达指定位置时输出什么”。

## 1. 分析与移植范围

本报告记录 `Venus_Servo_FPGA` 中 PSO 功能向 `FW_FPGA` 移植的实现过程。

源功能包含：

- `PSO.v`：顶层状态、脉冲输出及子模块连接。
- `EncPosCalc.v`：编码器位置变化量、插值和构造多圈位置。
- `EncPosCompare.v`：多圈与单圈目标比较、方向检测和更新屏蔽。
- `PulseWidth.v`：固定时基加可配置计数的脉冲宽度生成。

目标仓库保留原设计的三个子模块层次，不直接复制 Intel 乘法器 IP：

| 原子模块 | 目标子模块 | 职责 |
| --- | --- | --- |
| `EncPosCalc` | `pso_position_calculator` | 位置变化量、插值和构造多圈位置。 |
| `EncPosCompare` | `pso_position_compare` | 目标比较、方向检测和目标更新屏蔽。 |
| `PulseWidth` | `pso_pulse_width` | 可配置宽度的 PSO 脉冲生成。 |

顶层模块 [pso.v](../../../FPGA/FW_FPGA/src/module/pso.v) 负责连接三个子模块和统一状态。
子模块及其端口按照 `FW_FPGA` 的文件名、模块名、参数和 `i_` / `o_` 接口约定命名。

本次移植范围为：

- 迁移位置插值与多圈构造逻辑。
- 迁移正向、反向和双向比较语义。
- 迁移目标更新后的屏蔽周期。
- 迁移可配置宽度输出脉冲。
- 增加 `ready`、`busy`、`done` 和状态输出。
- 增加 CPU 读写寄存器接口。
- 将输出接入现有数字输出选择矩阵。
- 接入 `jucu_01` 和 `vecu_01` 顶层。
- 增加独立单元测试入口。

本次不包含：

- 多通道或输出窗口模式。
- 队列、事件重放或 PSO 脉冲日志。
- EtherCAT / CiA 402 软件对象映射。
- 板级时间精度、资源占用和时序闭合验证。

## 2. 功能概览

当前 `pso` 模块由以下功能块组成：

```text
                +---------------------------+
位置有效 ------> | 编码器变化量与方向计算  |
位置数据 ------> |                           |
                +-------------+-------------+
                              |
                              v
                +-------------+-------------+
补偿时间 ------>| 位置插值与多圈构造       |
                +-------------+-------------+
                              |
                              v
目标多圈 ------> +-------------+-------------+
目标单圈 ------> | 目标比较与穿越方向判断    |
比较模式 ------> |                           |
                +-------------+-------------+
                              |
                              v
                +-------------+-------------+
脉宽配置 ------> | ready/busy/done/脉冲输出  |
                +---------------------------+
```

### 2.1 位置变化量

每次 `i_position_valid=1` 时，模块采样 `i_encoder_position`，并计算与上一有效样本之间
的变化量。

单圈位置域为：

```text
0 <= position < 2^POSITION_WIDTH
```

变化量超过半圈时，按照最短路径解释为跨越单圈零点：

```verilog
if (position_delta_raw > POSITION_HALF)
    position_delta = position_delta_raw - 2^POSITION_WIDTH;
else
    position_delta = position_delta_raw;
```

`position_delta[POSITION_WIDTH]` 是方向符号位。后续正向、反向比较使用该符号位。

### 2.2 位置插值

原实现假定编码器位置约每 7500 个时钟更新一次，并按每 8 个时钟累加
`INTERPOLATION_STEP` 的方式估计两个编码器样本之间的位置。

相关默认参数为：

| 参数 | 默认值 | 含义 |
| --- | ---: | --- |
| `POSITION_WIDTH` | 23 | 单圈位置位宽；工程可在 20～23 位范围使用。 |
| `UPDATE_DIVIDE_CYCLES` | 8 | 插值分频计数。 |
| `INTERPOLATION_STEP` | 35 | 每次分频后的插值步长，保留原实现定点设置。 |
| `TARGET_HOLD_CYCLES` | 7500 | 目标更新后的禁止比较周期，保留原实现。 |
| `PULSE_BASE_CYCLES` | 12000 | 120 MHz 下约 100 μs 的脉冲基本时基。 |

位置插值使用有符号变化量和定点乘法。`i_correction_time` 作为额外的补偿分量，与原
实现的 `CorrectionTm` 对应。

> [!warning] 插值时间假设
> 当前实现仍保留原设计的时钟、分频、7500 周期屏蔽和 12000 周期时基假设。
> 如果编码器更新周期、系统时钟或补偿格式变化，必须重新参数化并重新仿真。

### 2.3 多圈构造

模块从插值后的位置变化检测跨零事件：

- 当前位置从最大值附近跳到零附近：多圈数增加。
- 当前位置从零附近跳到最大值附近：多圈数减少。

多圈数是 16 位回绕值。目标比较采用原实现的 16 位半程判定，目标与当前多圈数相差
超过 `0x8000` 时按回绕方向解释。

### 2.4 方向比较

比较模式定义如下：

| `i_compare_mode` | 含义 |
| ---: | --- |
| `00` | 不产生 PSO。 |
| `01` | 仅正向穿过目标。 |
| `10` | 仅反向穿过目标。 |
| `11` | 正向或反向均可触发。 |

目标更新时，模块锁存：

- `i_compare_multiturn`
- `i_compare_position[POSITION_WIDTH-1:0]`

并进入 `TARGET_HOLD_CYCLES` 个时钟的屏蔽状态，防止刚更新目标时使用尚未稳定的比较结果。

### 2.5 输出脉冲

检测到有效穿越时：

- `o_done` 产生一个时钟周期脉冲。
- `o_busy=1`，表示脉冲生成正在进行。
- `o_pulse=1`。
- `o_status=2'b10`，表示已触发。

脉冲宽度由两级计数实现：

```text
脉冲宽度 = (i_pulse_width + 1) × PULSE_BASE_CYCLES / i_clk
```

当 `i_clk=120 MHz`、`PULSE_BASE_CYCLES=12000` 时，基本时基约为 100 μs。

`i_pulse_width=0` 表示一个基本时基，不表示零宽度。

## 3. 顶层接口

### 3.1 参数接口

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `POSITION_WIDTH` | Integer | 编码器单圈位置位宽。 |
| `UPDATE_DIVIDE_CYCLES` | Integer | 位置插值计数分频周期。 |
| `INTERPOLATION_STEP` | Integer | 插值计数步长。 |
| `TARGET_HOLD_CYCLES` | Integer | 目标更新后的禁止比较周期。 |
| `PULSE_BASE_CYCLES` | Integer | 脉冲宽度的一个基本时基周期。 |

### 3.2 模块端口

| 端口 | 方向 | 位宽 | 说明 |
| --- | --- | ---: | --- |
| `i_clk` | Input | 1 | 系统时钟。 |
| `i_rst_n` | Input | 1 | 低有效异步复位。 |
| `i_position_valid` | Input | 1 | 编码器位置更新有效。 |
| `i_encoder_position` | Input | `POSITION_WIDTH` | 最新单圈编码器位置。 |
| `i_enable` | Input | 1 | PSO 功能使能。 |
| `i_compare_mode` | Input | 2 | 比较方向。 |
| `i_target_update` | Input | 1 | 上升沿锁存目标位置。 |
| `i_compare_multiturn` | Input | 16 | 目标多圈值。 |
| `i_compare_position` | Input | 32 | 目标位置；只使用低 `POSITION_WIDTH` 位。 |
| `i_correction_time` | Input | 16 | 位置补偿参数。 |
| `i_pulse_width` | Input | 16 | 输出脉冲宽度单位数。 |
| `o_ready` | Output | 1 | 允许继续处理比较，且当前未屏蔽、未输出。 |
| `o_busy` | Output | 1 | 输出脉冲正在生成。 |
| `o_done` | Output | 1 | 本次有效穿越检测完成。 |
| `o_pulse` | Output | 1 | PSO 数字输出。 |
| `o_status` | Output | 2 | `0` 禁用，`1` 目标更新屏蔽，`2` 已触发。 |

接口按照目标仓库约定使用：

- 小写下划线模块名和端口名。
- `i_` / `o_` 端口前缀。
- 低有效复位后缀 `_n`。
- 大写参数和本地常量。
- `ready/busy/done` 握手与状态信号。

## 4. 原接口到目标接口映射

| 原接口 | `FW_FPGA` 接口 | 迁移处理 |
| --- | --- | --- |
| 参数 `N` | `POSITION_WIDTH` | 默认提高为 23，并由顶层工程传入实际位宽。 |
| `Clk` | `i_clk` | 保持同一系统时钟域。 |
| `nReset` | `i_rst_n` | 保持低有效异步复位。 |
| `CompareMutiTurn` | `i_compare_multiturn` | 修正名称拼写并统一为小写端口。 |
| `CompareInfo_Pos[N-1:0]` | `i_compare_position` | 拆为明确的 32 位目标位置输入。 |
| `CompareInfo_Pos[31:30]` | `i_compare_mode` | 拆为明确的比较模式。 |
| `CompareInfo_Pos[29]` | `i_target_update` | 由目标更新寄存器上升沿驱动。 |
| `EncPos` | `i_encoder_position` | 增加独立 `i_position_valid`。 |
| `CorrectionTm` | `i_correction_time` | 保留 16 位补偿参数。 |
| `PSO_PulseWidth` | `i_pulse_width` | 保留 16 位脉冲宽度。 |
| `PSOSyncStatus` | `o_status` | 从 16 位压缩为 2 位标准状态，并通过状态寄存器读回。 |
| `PSOResult` | `o_pulse` | 增加 `ready/busy/done` 配套信号。 |
| `Mult18` IP | 内部有符号乘法 | 去除对源仓库 IP 的直接依赖。 |

与直接复制旧文件相比，当前实现的主要接口变化是：

1. 不再使用混合控制字段 `CompareInfo_Pos`。
2. 增加位置有效信号，明确位置更新边界。
3. 增加标准握手和生命周期状态。
4. 将模块实例名称和端口全部小写化。
5. 将宽度、屏蔽周期和脉冲时基参数化。

### 4.1 相对原设计的修改与兼容性

保留原设计的三个功能子模块和算法意图，并不代表内部逐拍行为完全相同。下表列出本次
移植中可以从 RTL 确认的修改：

| 项目 | Venus_Servo_FPGA 原实现 | FW_FPGA 移植实现 | 影响 / 验证要求 |
| --- | --- | --- | --- |
| 模块及端口 | `PSO`、`EncPosCalc`、`EncPosCompare`、`PulseWidth`；使用 `Clk`、`nReset` 等端口名。 | 顶层及子模块改为 `pso`、`pso_position_calculator`、`pso_position_compare`、`pso_pulse_width`；统一使用 `i_` / `o_` 端口。 | 属于接口和命名调整，原工程实例不能直接复用，需按新端口重新连接。 |
| 位置采样 | `EncPosCalc` 每个时钟采样 `EncPos`，通过与前一拍数据比较识别变化。 | 新增 `i_position_valid`，仅在有效信号到来时更新位置样本和位置增量。 | 更新边界改由上游显式提供；需验证 `senc_dr_done` 与位置数据在目标时钟域内的对齐关系。 |
| 乘法实现 | 使用 Intel `Mult18` IP，并在状态机中读取乘积的指定位段。 | 移除该 IP，改用 Verilog 有符号乘法表达式、算术右移和显式寄存器。 | 可移植性提高，但乘法器流水延迟、截位和综合资源可能不同；定点结果及输出延迟尚未做逐拍差分验证。 |
| 位置插值及补偿 | 由 `DivCounter` 状态机分拍装载乘法器输入、读取乘积并更新补偿位置。 | 使用参数化分频和步长，并以 `position_sample`、乘积右移结果计算位置。 | 虽保留插值与补偿功能意图，计算基准、流水时序和截位路径有变化；需用参考输入序列比较数值与时序。 |
| 单圈回绕判定 | 多圈更新比较阈值为 `2^N`（源代码常量 `{3'b001, {(N-1){1'b0}}}`）。 | 使用 `POSITION_HALF`，阈值为 `2^(POSITION_WIDTH-1)`。 | 阈值定义发生变化，可能改变多圈递增 / 递减的触发条件；需确认预期规格并补充正反向回绕测试。 |
| 目标屏蔽 | 目标更新上升沿后固定屏蔽 7500 个时钟。 | 屏蔽周期改为 `TARGET_HOLD_CYCLES` 参数；禁用时清零屏蔽计数器，并新增 `i_enable` 门控。 | 默认周期保持 7500，但可配置；禁用 / 重新使能行为是新增的控制语义。 |
| 脉冲触发和输出 | `PulseWidth` 检测输入的下降沿（`dly == 2'b10`），先等待 `PulseWidthCnt` 个时钟，再以每个时钟递增的计数器生成配置宽度。 | 当前实现检测上升沿（`trigger_shift == 2'b01`），检测到后立即拉高输出并锁存宽度；宽度计数器每经过一个 `PULSE_BASE_CYCLES` 才递增一次。 | 触发边沿、起始时刻、宽度采样时刻及宽度单位（原为时钟周期，现为基础周期）均有变化；不能视为时序等价，需确认需求后做差分仿真。 |
| 顶层控制字段 | 比较模式和目标更新标志打包在 `CompareInfo_Pos` 中；输出使用 `PSOResult` / `PSOSyncStatus`。 | 控制拆分为 `i_compare_mode`、`i_target_update` 等独立端口，新增 `o_ready`、`o_busy`、`o_done`、`o_status`。 | 上层控制协议改变；新握手和状态语义属于移植版扩展，不是旧接口的逐位替代。 |
| 工程集成 | PSO 使用源工程原有的实例和信号连接。 | 新增 CPU 读写寄存器映射，并接入 JUCU / VECU 顶层和数字输出选择矩阵；新增独立测试入口。 | 属于目标工程集成改动；寄存器地址和输出连接需分别在仿真、综合及板级验证中确认。 |

特别需要注意：移植版 `pso_pulse_width` 文件头描述为“下降沿检测”，但当前 RTL 条件
`trigger_shift == 2'b01` 实际检测的是上升沿。上表按 RTL 实际行为记录；该差异尚未通过
差分仿真确认，应在后续验证中决定是否调整实现或规格描述。

## 5. 时序语义

### 5.1 正常初始化和目标更新

推荐软件操作顺序为：

1. 写入目标位置低 16 位。
2. 写入目标位置高位。
3. 写入目标多圈值、补偿时间和脉冲宽度。
4. 保持 PSO_SET 的 enable 位为 1。
5. 将目标更新位从 0 写为 1。
6. 等待目标更新屏蔽时间结束。
7. 将目标更新位写回 0，为下一次更新准备下降沿。

目标更新信号是电平边沿接口。软件必须显式产生：

```text
target_update: 0 -> 1
```

连续保持为 1 不会重复加载目标。

### 5.2 比较时序

每次位置更新后，模块完成以下处理：

1. 计算新旧位置差。
2. 计算最短方向。
3. 按插值时序计算估计位置。
4. 检查单圈跨零并更新构造多圈数。
5. 比较目标和当前多圈 / 单圈位置。
6. 比较前后两个结果，判断是否穿过目标。
7. 根据方向模式产生一次 `o_done` 和输出脉冲。

目标更新后屏蔽期间，`o_ready=0`，`o_status=2'b01`。

### 5.3 脉冲重触发

PSO 当前没有脉冲队列。若脉冲仍在输出，模块不重新打开 `o_ready`，后续同方向穿越
是否需要可重复触发依赖于输入速度和当前脉冲宽度。

> [!warning] 脉冲期间事件
> 当前首版保留简单单脉冲语义，不保存脉冲期间的额外穿越事件。
> 如果产品需要窗口输出、脉冲队列或连续位置事件，必须在接口层增加明确行为。

## 6. CPU 寄存器映射

PSO 使用 `cpu_interface` 读写寄存器预留区域，不改变既有 PSO 之前的地址定义。

### 6.1 写寄存器

| CPU 地址 | 寄存器 | 位域 | 说明 |
| --- | --- | --- | --- |
| `0x005D` | `PSO_SET` | `[0]` | `enable`。 |
| `0x005D` | `PSO_SET` | `[2:1]` | 比较模式。 |
| `0x005D` | `PSO_SET` | `[3]` | 目标更新上升沿。 |
| `0x005D` | `PSO_SET` | `[15:4]` | 保留。 |
| `0x005E` | `PSO_CMP_MT` | `[15:0]` | 目标多圈数。 |
| `0x005F` | `PSO_CMP_POS_LO` | `[15:0]` | 目标单圈位置低 16 位。 |
| `0x0060` | `PSO_CMP_POS_HI` | `[15:0]` | 目标单圈位置高位；超出实际位宽部分无效。 |
| `0x0061` | `PSO_CORR_TIME` | `[15:0]` | 位置插值补偿参数。 |
| `0x0062` | `PSO_PULSE_WIDTH` | `[15:0]` | 脉冲宽度单位数。 |

这些地址对应
[write_register_map.v](../../../FPGA/FW_FPGA/src/module/write_register_map.v) 的
`o_wr_reg_93` 至 `o_wr_reg_98`。

### 6.2 读寄存器

| CPU 地址 | 寄存器 | 位域 | 说明 |
| --- | --- | --- | --- |
| `0x013C` | `PSO_STATUS` | `[1:0]` | `o_status`。 |
| `0x013C` | `PSO_STATUS` | `[2]` | `ready`。 |
| `0x013C` | `PSO_STATUS` | `[3]` | `busy`。 |
| `0x013C` | `PSO_STATUS` | `[4]` | `done` 当前值。 |
| `0x013C` | `PSO_STATUS` | `[15:5]` | 保留。 |

`done` 是一个时钟周期脉冲。普通 CPU 读取可能错过该脉冲；如果软件需要可靠消费事件，
后续应增加粘滞状态位和写 1 清除接口。

## 7. 工程集成

### 7.1 JUCU

[jucu_01.v](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v) 使用：

| PSO 输入 | JUCU 信号 | 说明 |
| --- | --- | --- |
| `i_position_valid` | `senc_dr_done` | 串行编码器数据接收完成。 |
| `i_encoder_position` | `reg_sedr_stpos0[22:0]` | 编码器单圈位置。 |
| `i_compare_multiturn` | `reg_pso_cmp_mturn` | CPU 写寄存器。 |
| `i_compare_position` | `reg_pso_cmp_pos` | CPU 写寄存器。 |
| `i_correction_time` | `reg_pso_corr_time` | CPU 写寄存器。 |
| `i_pulse_width` | `reg_pso_pulse_width` | CPU 写寄存器。 |
| `o_pulse` | `pso_output` | 连接数字输出选择矩阵。 |

位置宽度参数为 `SENC_SPOS_MAX_BITS=23`。

### 7.2 VECU

[vecu_01.v](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.v) 使用同样的数据流，
位置宽度参数为 `SENC_MAX_RES=23`。

PSO 输出连接到 `digio_interface.i_pso`。实际引脚输出仍由 `reg_dio_set` 选择；当数字输出
通道选择 PSO 后，通道输出 `o_pulse`。

### 7.3 功能宏

以下工程配置启用了 PSO：

| 文件 | 宏 |
| --- | --- |
| [jucu_01/project_defines.vh](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/project_defines.vh) | `PSO_EN` |
| [vecu_01/project_defines.vh](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/project_defines.vh) | `PSO_EN` |

宏关闭时：

- PSO 模块不实例化。
- `cpu_interface` 的 PSO 端口不出现。
- PSO 写寄存器端口保留为空连接。
- 数字输出矩阵的 PSO 输入固定为 0。

## 8. 文件清单

| 文件 | 作用 |
| --- | --- |
| [pso.v](../../../FPGA/FW_FPGA/src/module/pso.v) | PSO 顶层连接、状态和握手。 |
| [pso_position_calculator.v](../../../FPGA/FW_FPGA/src/module/pso_position_calculator.v) | 原 `EncPosCalc` 对应子模块。 |
| [pso_position_compare.v](../../../FPGA/FW_FPGA/src/module/pso_position_compare.v) | 原 `EncPosCompare` 对应子模块。 |
| [pso_pulse_width.v](../../../FPGA/FW_FPGA/src/module/pso_pulse_width.v) | 原 `PulseWidth` 对应子模块。 |
| [cpu_interface.v](../../../FPGA/FW_FPGA/src/module/cpu_interface.v) | PSO CPU 寄存器端口与地址映射。 |
| [jucu_01.v](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v) | JUCU 顶层实例化和数字输出连接。 |
| [vecu_01.v](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.v) | VECU 顶层实例化和数字输出连接。 |
| [jucu_01.qsf](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf) | JUCU Quartus 源文件列表。 |
| [vecu_01.qsf](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.qsf) | VECU Quartus 源文件列表。 |
| [sources.f](../../../FPGA/FW_FPGA/script/verilator_lint/sources.f) | Verilator 公共源列表。 |
| [pso_tb.v](../../../FPGA/FW_FPGA/tb/unit/pso/pso_tb.v) | PSO 单元测试。 |
| [pso_sim.do](../../../FPGA/FW_FPGA/tb/unit/pso/pso_sim.do) | ModelSim / Questa 仿真入口。 |
| [pso_sim.bat](../../../FPGA/FW_FPGA/tb/unit/pso/pso_sim.bat) | 单元测试批处理入口。 |

## 9. 测试与验证

### 9.1 已增加的测试场景

[pso_tb.v](../../../FPGA/FW_FPGA/tb/unit/pso/pso_tb.v) 当前包括：

| 测试 | 验证内容 |
| --- | --- |
| 复位 | 所有输出和状态恢复到非活动状态。 |
| 目标加载 | 更新沿后进入屏蔽状态并最终恢复 `ready`。 |
| 正向穿越 | 从目标左侧移动到右侧时产生 `done` 和脉冲。 |
| 反向穿越 | 从目标右侧移动到左侧时产生 `done` 和脉冲。 |
| 零脉宽配置 | 按一个基本时基结束输出。 |
| 禁用 | 立即清除 `ready/busy/done/pulse/status`。 |

测试目录按照目标仓库约定包含 `_tb.v`、`_sim.do` 和 `_sim.bat`。

### 9.2 当前验证记录

| 验证 | 结果 |
| --- | --- |
| VS Code / Verilog 编辑器诊断 | 目标仓库文件诊断无错误。 |
| 命名、制表符和行宽检查 | 新增 RTL 和测试代码未发现 Tab；仅模块分隔线超过 100 字符。 |
| Verilator | 尚未实际执行；运行权限被拒绝。 |
| ModelSim / Questa | 尚未实际执行；执行权限被拒绝。 |
| Quartus 综合 | 尚未执行。 |
| 原 PSO 差分仿真 | 尚未完成。 |
| 时序分析 | 尚未执行。 |
| 板级验证 | 尚未执行。 |

因此，当前状态为**RTL 和工程集成已完成，工具链及板级验证待完成**。

## 10. 风险评估

### 10.1 算术实现风险

原 `EncPosCalc` 使用 `Mult18` 乘法器 IP，目标实现去除了该 IP 依赖，并使用 Verilog
乘法表达式。该变化可提高源码可移植性，但可能增加组合路径和 DSP 资源压力。

建议完成以下验证：

1. Quartus 编译后检查 DSP / 逻辑资源。
2. 检查 120 MHz 时序裕量。
3. 必要时改为参数化流水线乘法器或供应商 IP。

### 10.2 插值参数风险

原实现固定假定：

- 120 MHz 主时钟。
- 编码器约 62.5 μs 更新。
- 每 8 个时钟累计一次插值。
- 7500 个时钟的目标更新屏蔽。

目标工程如果改变编码器读取周期或系统时钟，不能只搬运默认值，必须同步调整参数。

### 10.3 CPU 写寄存器一致性风险

目标位置由 32 位寄存器拆分为两个 16 位写操作。CPU 非原子地修改位置时，PSO 必须在
目标更新位之后才采样完整目标。软件不得在更新过程中改动目标寄存器。

建议软件严格执行：

```text
设置所有目标参数
    -> 目标更新位 0->1
    -> 等待状态离开屏蔽态
    -> 目标更新位 1->0
```

### 10.4 done 脉冲消费风险

`o_done` 只有一个时钟周期，CPU 并行总线读取可能错过。当前状态寄存器只能反映瞬时值。
如果软件要求事件确认，应增加粘滞位：

```text
event_pending = compare_trigger OR event_pending
event_pending = 0 when clear command
```

### 10.5 位置数据一致性风险

`i_encoder_position` 依赖 `i_position_valid` 标识有效更新。顶层当前以 `senc_dr_done`
表示新位置有效。该信号、位置寄存器和多圈构造之间是否严格属于同一时钟拍，需结合
`senc_resolver` 和实际编码器时序继续确认。

### 10.6 多圈位置风险

目标模块内部构造多圈位置，而 CPU 配置直接提供目标多圈值。为避免不同方向、复位和
单圈回绕导致起始值不一致，产品软件需要明确 PSO 初始同步策略。

需要确认：

- 模块使能时初始多圈值如何与编码器当前多圈值对齐。
- 编码器重新初始化后是否重新加载 PSO。
- 16 位多圈回绕是否满足最大行程要求。

## 11. 后续优化建议

### 11.1 软件可观测性

建议增加：

- 粘滞事件标志。
- 事件确认 / 清除命令。
- 配置确认状态。
- 非法比较模式或参数错误状态。
- 当前估计位置和构造多圈值只读寄存器。

### 11.2 数学可验证性

建议将以下参数明确写入规格：

```text
位置增量定标 = interpolation_step / 2^15
补偿定标 = correction_time / 2^12
脉冲单位 = PULSE_BASE_CYCLES / i_clk
```

并使用固定输入序列建立参考模型，完成原 RTL 和目标 RTL 的逐拍差分测试。

### 11.3 资源与时序

为避免乘法器成为关键路径：

1. 先执行 Quartus 综合和时序分析。
2. 如果时序不满足，优先在乘法输入和输出增加流水线寄存器。
3. 如果 DSP 数量不足，考虑使用移位累加代替乘法器，但必须重做定点误差验证。

### 11.4 接口版本化

当前 CPU 接口为首版实现。建议增加只读能力寄存器，至少包含：

| 字段 | 说明 |
| --- | --- |
| PSO 版本 | 寄存器和状态位版本。 |
| 位置位宽 | 当前硬件 `POSITION_WIDTH`。 |
| 功能能力 | 单圈、多圈、插值和方向模式支持。 |
| 脉冲时基 | 最小脉冲单位。 |
| 目标屏蔽周期 | 以系统时钟或微秒表示。 |

软件在使能 PSO 前读取能力寄存器，不应仅凭寄存器地址相同而假定语义相同。

## 12. 建议验收顺序

1. 使用 ModelSim / Questa 运行 [pso_sim.bat](../../../FPGA/FW_FPGA/tb/unit/pso/pso_sim.bat)。
2. 使用 Verilator 对 [pso.v](../../../FPGA/FW_FPGA/src/module/pso.v) 和两个工程顶层执行静态检查。
3. 增加原 `PSO` 与新 `pso` 的逐拍差分测试，覆盖 20 位和 23 位位置。
4. 增加多圈前向 / 反向回绕测试。
5. 增加目标更新、长脉宽、重复触发和异步复位测试。
6. 完成 Quartus 资源和 120 MHz 时序分析。
7. 使用真实编码器样本验证插值方向、误差和输出延迟。
8. 在示波器和位置记录仪上验证 PSO 脉冲相位、宽度和抖动。

## 13. 本次移植结论

当前移植完成了 PSO 核心 RTL、CPU 寄存器、JUCU / VECU 顶层连接和数字输出选择矩阵接入。
模块内部保留原设计的三层结构：位置计算、位置比较和脉冲宽度生成；所有目标子模块及端口
已按照 `FW_FPGA` 规范重新命名，并增加位置有效、握手和状态信号。

功能上保留了原设计的：

- 单圈位置插值。
- 构造多圈数。
- 前向、反向和双向目标穿越。
- 目标更新屏蔽。
- 固定时基加可编程脉冲宽度。

当前仍需重点完成：

- 原实现与目标实现的差分仿真。
- ModelSim / Questa 和 Verilator 实际执行。
- Quartus 资源和时序分析。
- `done` 事件的可靠消费机制。
- 编码器有效信号、初始多圈对齐和软件操作时序验证。
