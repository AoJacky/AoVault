# E550 电流环 PI 参数：原理与代码

本文把电流环参数分成三层说明：

1. **控制原理**：电机电气模型与 PI 的作用。
2. **MCU 计算**：如何把电机、驱动器参数换算成 FPGA 定点系数。
3. **FPGA 执行**：系数如何进入 D/Q 电流调节器，以及限幅和抗积分饱和。

文中的数值例子来自代码内置参数，仅用于演示计算，不代表任何现场设备的实际值。

## 1. 先看结论

- 电流环参数不是直接以物理单位写给 FPGA。MCU 根据电机数据、驱动器数据、电流环模式和系数比例计算定点值，再将 `KpIdq`、`KiIdq` 写入 FPGA。
- `17.11` 和 `17.12` 是 Kp/Ki 的调整系数，不是最终 PI 系数。
- FPGA 的 `KpFoc`、`KiFoc` 是定点数。不能直接把它们解释为 V/A 或 V/(A·s)。
- D、Q 两轴通常共用同一组 PI 参数，但 UV 增益调试模式会改变 Q 轴系数和积分误差限值。
- 代码中的模式 0 和模式 1 使用不同公式；尤其 Ki 的除数不同，不能把两个模式的结果简单按比例换算。

## 2. 参数来源与输入

### 2.1 电机数据源

电机数据源选择逻辑位于 [MTRS.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/ControlComponents/Function/MTRS.c#L74)：

| 数据源 | 行为 |
|---|---|
| 内置 | 按电机型号从内置表复制整组电机参数 |
| 用户输入 | 使用用户设置的电机参数 |
| 编码器 | 等待编码器提供电机数据 |

例如，[CFG_MotorRating.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/Configuration/CFG_MotorRating.c#L891) 中有 400 V、1.5 kW 电机 DSM10L-1KW5-304 的内置数据。SmartAbs 的 MTP 读取成功后也会更新电流环带宽和相关系数，见 [ENC_SmartAbs.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/ControlComponents/Function/ENC_SmartAbs.c#L643)。计算现场值之前，应先确定设备实际使用的数据源；不能只看内置表。

### 2.2 面板参数和单位

下表编号以 EC 400 参数表为准，定义见 [PanelParameterList.h](../../E550/Mars_Servo_SW/Application/E550_EC_400_Firmware/Include/PanelParameterList.h#L342)：

| 参数 | 含义 | 内部单位或说明 |
|---|---|---|
| 17.00 | 电机数据源 | 内置、用户输入或编码器 |
| 17.01 | 电机型号 | 型号表索引 |
| 17.07 | 电流环带宽 | Hz |
| 17.08 | 解耦系数 | 0.1%；1000 = 100% |
| 17.09 | 抗积分饱和系数 | 0.1%；1000 = 100% |
| 17.10 | 反电动势补偿系数 | 0.1%；1000 = 100% |
| 17.11 | Kp 调整系数 | 0.1%；1000 = 100% |
| 17.12 | Ki 调整系数 | 0.1%；1000 = 100% |
| 17.15 | 电机额定电流 | 0.01 A |
| 17.26 | 电机相电阻 | mΩ |
| 17.27 | 电机相电感 | 0.01 mH |
| 19.06 | 电流环模式 | 0 或 1 |

MCU 初始化时将驱动器和电机额定数据组合到 `T_FpgaInit`，包括额定电流、电阻、电感、标准母线电压、带宽、Kp/Ki 系数、电流环频率和模式，见 [PROC_Init.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/ControlProcesses/PROC_Init.c#L214)。计算表达式使用这些字段的**原始整数值**，而不是先转换成 A、Ω、H、V 后再计算。

## 3. PI 原理：用于理解参数关系

忽略轴间耦合和反电动势时，电机单轴电气模型可近似写成：

```text
u = R*i + L*di/dt
I(s) / U(s) = 1 / (L*s + R)
e = i_ref - i_fb
u_PI = Kp*e + Ki*积分(e)
```

- **Kp** 根据当前电流误差立即产生电压修正。
- **Ki** 累积误差，帮助消除稳态偏差。
- 增大 Kp 或 Ki 会改变闭环响应；过大的增益可能导致振荡、噪声放大或更频繁地触及电压限制。

针对简化对象，常见的理想 PI 设计会选择目标角频率 `ωc = 2π*fc`，并令：

```text
Kp = L*ωc
Ki = R*ωc
```

这使 PI 零点与简化电机对象的极点相配合。它有助于理解代码中 Kp 与电感、Ki 与电阻的关系，但**不是** MCU 代码表达式的完整推导。实际固件还处理电流、电压归一化、离散积分和定点位宽，因此不要把理论物理增益直接填入 FPGA 寄存器。

FPGA 的 PI 结构和运算可在 [FocRegu.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocRegu.v#L5) 中查看。

## 4. MCU 如何计算 Kp 和 Ki

计算实现在 [FPGA_Init.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/FPGA/FPGA_Init.c#L377)。定义下列符号为结构体中的原始整数：

| 符号 | 对应字段 | 单位 |
|---|---|---|
| `I` | `u32RatedCur` | 0.01 A |
| `R` | `u32Rs` | mΩ |
| `L` | `u32Ls` | 0.01 mH |
| `V` | `u16StdVdc` | 0.1 V |
| `B` | `u16CurLoopBandWidth` | Hz |
| `P` | `u16CurLoopKpCoeff` | 0.1% |
| `Q` | `u16CurLoopKiCoeff` | 0.1% |

下面的公式是源码运算的简写。乘除均为整数运算，必须保留源码中的先后顺序；`>> n` 表示无符号右移 n 位。

### 4.1 模式 0

```text
KpIdq = ((I * L * B * P * 1192) / (V * 1000)) >> 16

KiIdq = (((I * R * B * Q * 119262) / (V * 1000))
         / 312500) >> 10
```

### 4.2 KpIdq 的推导

本节从电流反馈编码、FPGA PI 运算和电压编码推导寄存器与物理比例增益的关系。为避免混淆，先区分三类量：

| 符号        | 含义                       |
| --------- | ------------------------ |
| `e`       | 物理电流误差，单位 A              |
| `E`       | FPGA PI 使用的电流误差编码        |
| `Kreg`    | MCU 写入 FPGA 的 `KpIdq` 整数 |
| `Kp_phys` | 期望的物理比例增益，单位 V/A         |
| `Ustd`    | 标准母线电压，单位 V              |
| `Irated`  | 电机额定电流，单位 A              |
| `g`       | MCU 电流缩放常数 `11585/65536` |

推导假设电流采样及坐标变换保持线性、给定和反馈采用一致的电流编码，且电压环节工作在线性未限幅区域。它用于把寄存器与物理增益联系起来，不表示这些假设在所有运行工况都成立。

#### 4.2.1 电流误差编码

采样端先将物理电流按量程 `MHC` 编码：

```text
采样编码 ≈ i / MHC × 16384
```

MCU 对 `IfbCoef` 的计算为：

```text
IfbCoef ≈ MHC / Irated × 4096 × g
g = 11585 / 65536 ≈ 0.1767730713
```

FPGA 的 [CurrentScaled.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/CurrentScaled.v#L91) 按 Q12 缩放，即乘 `IfbCoef` 后右移 12 位。因此：

```text
电流环编码
≈ (i / MHC × 16384) × IfbCoef / 4096
≈ i × 16384 × g / Irated
```

`MHC` 在理想实数关系中抵消；真实整数乘除、滤波和截位会带来量化误差。因给定与反馈使用同一编码，物理电流误差 `e` 对应：

```text
E ≈ e × 16384 × g / Irated                 ……(1)
```

#### 4.2.2 从寄存器到物理比例增益

FPGA 的 [FocRegu.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocRegu.v#L145) 对比例乘积取 `Result[35:11]`；D/Q 实例配置 `KPSCALE=11`。忽略位宽和截断：

```text
比例电压编码 Up ≈ Kreg × E / 2048          ……(2)
```

固件的电压标幺基数为 `16384`，且 `Ustd` 对应该基数，因此在线性区近似：

```text
物理比例电压 up ≈ Up × Ustd / 16384       ……(3)
```

将式 (1) 代入式 (2)，再代入式 (3)：

```text
up ≈ [Kreg / 2048 × e × 16384 × g / Irated]
     × Ustd / 16384

   ≈ e × Kreg × g × Ustd / (2048 × Irated)
```

所以：

```text
Kp_phys = up / e
        ≈ Kreg × g × Ustd / (2048 × Irated) ……(4)
```

反解寄存器值：

```text
Kreg ≈ Kp_phys × 2048 × Irated / (g × Ustd) ……(5)
```

式 (5) 是由当前编码和 FPGA 比例运算得到的寄存器换算关系；它尚未指定期望的 `Kp_phys`。

#### 4.2.3 与常见理想 Kp 设计比较

对简化电机模型，常见的理想 PI 设计取：

```text
Kp_phys = L_H × 2π × B
```

若把 MCU 的调节比例 `P/1000` 也作用于该目标，则作为比较假设：

```text
Kp_phys = L_H × 2π × B × P / 1000
```

代入式 (5)：

```text
Kreg_ideal
≈ (2048 × 2π / g)
  × Irated × L_H × B / Ustd
  × P / 1000

2048 × 2π / g ≈ 72793.69
```

为与 MCU 公式比较，令 `I`、`L`、`V` 分别表示 `u32RatedCur`（0.01 A）、`u32Ls`（0.01 mH）、`u16StdVdc`（0.1 V）。则：

```text
Irated = I × 0.01 A
L_H    = L × 10^-5 H
Ustd   = V × 0.1 V
```

所以物理单位换成源码原始整数时会产生 `0.01 × 10^-5 / 0.1 = 10^-6`：

```text
Kreg_ideal
≈ 72793.69 × 10^-6
  × I × L × B / V × P / 1000
≈ 0.07279369 × I × L × B / V × P / 1000
```

而 MCU 的模式 0 实际计算在忽略整数截断时为：

```text
Kreg_code
≈ I × L × B × P × 1192 / (V × 1000 × 65536)
≈ 0.01818848 × I × L × B / V × P / 1000
```

两者的比例约为：

```text
0.01818848 / 0.07279369 ≈ 0.24986
```

也就是说，在上述编码及线性假设下，模式 0 的代码 Kp 约为按 `L_H × 2πB` 得到的理想比较值的四分之一。反推代码等效物理增益：

```text
Kp_phys_code ≈ 1.56994 × L_H × B × P / 1000
```

而 `2π ≈ 6.28319`。此差异是源码数值和模型假设下的比较结果；现有代码不足以确认它来自带宽定义、其他标幺约定或历史设计选择，不能据此断言实际闭环带宽等于 `B/4`。

模式 0 MCU 原始整数计算为：

```text
T = floor(I × L × B × P × 1192 / (V × 1000))
KpIdq = T >> 16
```

这里 FPGA 的 `>> 11` 是 Kp 乘积的缩放；MCU 的 `>> 16` 则还原源码转换常数的 Q16 编码，二者是不同步骤。旧版顶层的 Kp 公式注释见 [PmsmCtrlTop_Mars.v](../../E550/Mars_Servo_FPGA/src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v#L465)，但上述推导以当前 MCU 运算和 FPGA 实际位切片为依据；注释不能消除两者之间的系数差异。

### 4.3 KiIdq 的推导及代码常数

#### 4.3.1 FPGA 积分递推与梯形离散化

[FocRegu.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocRegu.v#L118) 将限幅后的当前和前一周期误差相加：

```text
iiErr[n] = iErr[n] + iErr[n-1]
```

D/Q PI 实例使用 `KISCALE=16`。FPGA 把 `KiReg × iiErr` 累加到内部积分累加器，再取 `iOut[35:16]` 作为积分输出。忽略截断、限幅和回退：

```text
UiCode[n] ≈ UiCode[n-1]
            + KiReg / 65536 × (E[n] + E[n-1]) ……(6)
```

连续 PI 积分项是 `ui(t)=Ki_phys×∫e(t)dt`。用梯形法离散化时：

```text
Δui[n] ≈ Ki_phys × Ts / 2 × (e[n] + e[n-1])
```

FPGA 的误差编码仍由式 (1) 给出，电压编码按 `16384 ↔ Ustd` 换算。将这两个比例代入式 (6)，并将一次积分输出增量换为物理电压：

```text
Δui
≈ KiReg / 65536 × (e[n] + e[n-1])
  × 16384 × g / Irated × Ustd / 16384

≈ KiReg / 65536 × (e[n] + e[n-1])
  × g × Ustd / Irated
```

令 FPGA 增量与梯形积分的物理增量相等，并使用 `Ts=1/Fs`：

```text
KiReg
≈ Ki_phys × 65536 × Irated
  / (2 × Fs × g × Ustd)                    ……(7)
```

这里的 `1/2` 来自梯形法使用相邻两次误差的平均值；`65536` 来自 FPGA 积分输出的 Q16 缩放；`1/Fs` 是连续积分增益换算到每次更新的周期。

#### 4.3.2 由连续积分增益推导 MCU 系数

用简化电机模型常见的理想 PI 目标作比较：

```text
Ki_phys = R_ohm × 2π × B × Q / 1000
```

将其代入式 (7)，并用源码原始单位表示：

```text
R_ohm = R × 0.001
Irated = I × 0.01
Ustd = V × 0.1

KiReg
≈ [65536 × 2π / (2 × g) × 0.0001]
  × I × R × B × Q / (V × 1000 × Fs)
```

代入 `g=11585/65536`：

```text
65536 × 2π / (2 × g) × 0.0001 ≈ 116.4699
116.4699 × 2^10 ≈ 119265.18
```

因此，若有效积分更新频率为 `Fs`，用 Q10 表示常数后可写为：

```text
KiReg
≈ I × R × B × Q × 119265
  / (V × 1000 × Fs × 1024)
```

MCU 源码使用 `119262`，与该模型计算的 `119265.18` 接近。这个吻合说明代码常数与上述缩放及梯形积分模型相容，但**不能单凭数值吻合证明作者的设计推导或运行时有效更新频率**。

模式 0 的实际 C 运算顺序为：

```text
T0 = floor(I × R × B × Q × 119262 / (V × 1000))
T1 = floor(T0 / 312500)
KiIdq = T1 >> 10
```

`119262` 的 Q10 还原对应 MCU 的 `>>10`；FPGA 侧则以 `>>16` 从积分累加器取得积分输出。不要将这两个定点缩放混为一谈。复算时应遵从 C 代码的逐步整数除法，而非只用合并后的近似式。

### 4.4 参数影响

- Kp 随相电感 `L`、带宽 `B` 和 Kp 比例 `P` 增大而增大。
- Ki 随相电阻 `R`、带宽 `B` 和 Ki 比例 `Q` 增大而增大。
- 额定电流 `I` 与标准母线电压 `V` 也参与计算和归一化。
- Kp 的当前计算常数与按 `L×2πB` 作比较所得的理想系数约差 4 倍；仓库内不足以确认差异的设计意图。
- Ki 常数 `119262`（Q10）在给定电流、电压缩放和梯形积分模型下接近推导值，但还依赖有效积分更新频率。
- 模式 0 的 Ki 除数 `312500` 对应 [FPGA_Desc.h](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/FPGA/FPGA_Desc.h#L56) 中的 `CUR_LOOP_REGULATE_FREQ`。当前 400 V RTL 的连续采样路径也可推导出 312500 次/秒的 FOC 触发；推导和生效条件见[第 7.3 节](#73-fpga-中的电流环触发周期)。

### 4.5 模式 1

模式 1 将带宽替换为整数右移后的 `B >> 2`，并将 Ki 的固定除数替换为驱动器配置的电流环频率：

```text
B_mode1 = B >> 2

KpIdq = ((I * L * B_mode1 * P * 1192) / (V * 1000)) >> 16

KiIdq = (((I * R * B_mode1 * Q * 119262) / (V * 1000))
         / u32CurLoopFreq) >> 10
```

因此在其他输入相同的情况下，模式 1 的 Kp 大致为模式 0 的四分之一；Ki 同时受到不同除数影响，不能简单地按四分之一换算。模式还会改变调制配置：模式 0 选用 SUCCESIVE 并启用 PWM shaping，模式 1 选用 PERIOD 并禁用 shaping，见 [FPGA_Init.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/FPGA/FPGA_Init.c#L823)。

### 4.6 整数范围注意事项

- Kp 在右移后转为 `uint32`，随后限制到 `0...65535`。
- Ki 右移后直接转为 `uint16`，代码中没有对应的显式饱和。
- 乘法中间值使用 `uint64`，但非常大的输入仍应检查乘积是否溢出；转为较窄类型时也会截断。
- 所以，上述公式用于说明正常配置下的计算关系。验证特定极端配置时，应按 C 的整数类型、每次除法截断和类型转换逐步复算。

## 5. 完整的模式 0 算例

取内置 400 V、1.5 kW 电机 DSM10L-1KW5-304，见 [CFG_MotorRating.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/Configuration/CFG_MotorRating.c#L891)：

| 输入 | 原始值 | 对应物理值 |
|---|---:|---:|
| 额定电流 `I` | 510 | 5.1 A |
| 相电阻 `R` | 585 | 0.585 Ω |
| 相电感 `L` | 642 | 6.42 mH |
| 带宽 `B` | 3000 | 3000 Hz |
| Kp 系数 `P` | 1000 | 100% |
| Ki 系数 `Q` | 1000 | 100% |

示例 FSA2 驱动器标准母线 `V=5370`（537 V）、电流环频率 16000 Hz，见 [CFG_DrvRating.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/Configuration/CFG_DrvRating.c#L380)。

模式 0 按代码顺序计算：

```text
Kp:
510 * 642 * 3000 * 1000 * 1192
    = 1170853920000000
1170853920000000 / (5370 * 1000)
    = 218036111       // 整数除法
218036111 >> 16
    = 3326

Ki:
510 * 585 * 3000 * 1000 * 119262
    = 106745453100000000
106745453100000000 / (5370 * 1000)
    = 19878110446      // 整数除法
19878110446 / 312500
    = 63609
63609 >> 10
    = 62
```

因此该**示例**的模式 0 结果是 `KpIdq=3326`、`KiIdq=62`。相同输入在模式 1 且 `u32CurLoopFreq=16000` 时，结果为 `KpIdq=831`、`KiIdq=303`。这些是根据内置数据计算的例子，不是现场读取值，也不是调参建议。

进一步用前述物理换算核对模式 0 的结果。FSA2 的 `MHC=4000`（40 A），见 [CFG_DrvRating.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/Configuration/CFG_DrvRating.c#L389)：

```text
g = 11585 / 65536 ≈ 0.17677307
IfbCoef ≈ 4000 × 4096 × g / 510 ≈ 5678
每 1 A 的电流误差编码 E ≈ 16384 × g / 5.1 ≈ 567.89
```

在前述线性、未限幅假设下，代码 Kp 的等效物理增益为：

```text
Kp_phys_code ≈ 3326 × g × 537 / (2048 × 5.1)
             ≈ 30.23 V/A

按 Kp_phys = L_H × 2πB 作比较：
Kp_phys_ideal = 0.00642 × 2π × 3000
              ≈ 121.01 V/A
```

两者约为四分之一的关系与第 4.2 节从通用公式得到的比例一致，不代表已经确认了代码采用该比例的设计意图。

对 Ki，若有效积分更新频率为第 7.3 节推导的 `Fs=312500 Hz`：

```text
Ki_phys_ideal = 0.585 × 2π × 3000
              ≈ 11026.99 V/(A·s)

Ki_phys_code ≈ KiReg × 2 × Fs × g × Ustd
               / (65536 × Irated)
             ≈ 62 × 2 × 312500 × g × 537
               / (65536 × 5.1)
             ≈ 11005.56 V/(A·s)
```

这两者接近，前提是 `Fs=312500 Hz` 确为实际积分更新频率，且未触发限幅、积分回退或禁用。

## 6. MCU 到 FPGA 的数据路径

1. [PROC_Init.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/ControlProcesses/PROC_Init.c#L214) 组装驱动器和电机初始化数据。
2. [FPGA_Init.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/FPGA/FPGA_Init.c#L377) 中的配置代码计算 Kp、Ki，并写到 MCU 的 FPGA 配置映射。
3. FPGA 的 [WriteReg1.v](../../E550/Mars_Servo_FPGA/src/McuInterface/RWReg/WriteReg1.v#L261) 将配置地址 `0x016` 写入 `KpFoc`，`0x018` 写入 `KiFoc`。
4. [FocSwitch.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocSwitch.v#L329) 选择 D/Q 轴实际使用的 PI 系数。
5. [FocTop.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocTop.v#L207) 实例化 D、Q 两个 `FocRegu`。

FPGA 复位默认系数不是 MCU 完成正常配置后的现场系数。要确认运行时系数，应查 MCU 下发值或 FPGA 寄存器读回值。

## 7. FPGA 中的离散 PI 运算

### 7.1 比例项

`FocRegu` 的 `Err` 为给定减反馈：

```text
Err = Ref - Fbk
P_output ≈ KpFoc * Err / 2^11
```

D/Q 调节器的实例化参数是 `KPSCALE=11`、`KISCALE=16`。比例乘积通过位切片右移实现缩放；`KpFoc` 因而是定点系数，不是直接以物理单位表示的 Kp。

### 7.2 积分项

FPGA 对积分误差做限幅后，把当前误差和前一周期误差相加，再乘以 Ki 并累加：

```text
iErr[n] = clamp(Err[n])
iiErr[n] = iErr[n] + iErr[n-1]
acc[n] = acc[n-1] + KiFoc * iiErr[n]
I_output ≈ acc[n] / 2^16
```

误差求和形式与梯形离散积分相似。累加器保留低位，因此小于一个输出编码 LSB 的单次增量仍可能逐周期累积。`KiFoc` 已包含本项目的定点换算，不能不经换算直接视作连续时间 `Ki`。

以示例的 `KpFoc=3326`、`KiFoc=62` 为例，假设误差稳定为 4096 且不触发限幅或回退：

```text
比例输出 = 3326 * 4096 / 2048 = 6652
稳态单次积分输出增量
          = 62 * (4096 + 4096) / 65536
          = 7.75 个输出编码
```

这里的 4096 是归一化数字编码，不是 4096 A。首次积分更新取决于上一周期误差，不一定等于稳态增量。

### 7.3 FPGA 中的电流环触发周期

Ki 换算中的频率 `Fs` 应对应电流误差及 PI 积分实际更新的间隔，而不应仅凭宏名称推断。对当前 400 V FPGA 构建的连续采样路径，可从时钟、Sinc3 抽取和 FOC 启动脉冲逐级推导。

#### 7.3.1 FPGA 时钟和 Sinc3 调制时钟

400 V 工程的 [时钟约束](../../E550/Mars_Servo_FPGA/route_Mars/PmsmCtrlTop_Mars.sdc#L42) 给 `ClkIn` 设定 20 ns 周期，即 50 MHz。[PLL 配置](../../E550/Mars_Servo_FPGA/core/Pll.v#L119) 的 `c0` 由该输入时钟乘 12、除 5，顶层将 `c0` 接为 `Clk`：

```text
Clk = 50 MHz × 12 / 5 = 120 MHz
```

[Sinc3ClkGen.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/FeedbackHandler/SINC3/Sinc3ClkGen.v#L12) 的计数器按 0 到 5 循环，`MClk` 在计数值大于 2 时为高。Sinc3 检测该时钟的下降沿，因此采样调制时钟的下降沿重复频率为：

```text
MClk = 120 MHz / 6 = 20 MHz
```

#### 7.3.2 连续采样的抽取周期

在当前顶层，[FocSwitch 的 CtrlMode 接常量 1](../../E550/Mars_Servo_FPGA/src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v#L1421)，因此除 UV 增益调试外，`ModulateMode` 为 1。在此连续采样模式下，[Sinc3Ctrl.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/FeedbackHandler/SINC3/Sinc3Ctrl.v#L63) 令 `Decimation=1` 并持续使能 U/V 电流采样。

[Sinc3.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/FeedbackHandler/SINC3/Sinc3.v#L41) 对 `Decimation=1` 设置 `MCount=63`。计数器从 63 递减到 0，每 64 个 MClk 下降沿产生一次滤波完成脉冲：

```text
Sinc3 完成频率 = 20 MHz / 64 = 312500 次/秒
完成间隔       = 64 / 20 MHz = 3.2 μs
```

#### 7.3.3 从采样完成到 D/Q PI

信号链为：

```text
IuDonePulse
  → TmSqenCtrl 的 DoneSample 延迟/边沿检测
  → FocStartPulse
  → FocSwitch 的流水线 DonePulse (CurtLoopStartPulse)
  → FocTop 的 StartPulse
  → DqScaleDonePulse
  → D、Q 两个 FocRegu 的 StartPulse
```

`TmSqenCtrl` 连续模式下的 FOC 启动由滤波完成信号的延迟边沿生成；当前 RTL 的 `DoneSample` 表达式两次都引用 `IuDoneDly`，没有合并 `IvDoneDly`，见 [TmSqenCtrl.v](../../E550/Mars_Servo_FPGA/src/SysHandler/SeqCtrl/Sq_400/TmSqenCtrl.v#L248)。`FocSwitch` 和 FOC 各运算模块会增加固定的时钟级延迟，但在没有丢脉冲或额外重启时，这些延迟不会改变稳定状态下的重复间隔。因此本路径中 D/Q PI 的正常启动间隔同样为 `3.2 μs`，即 `312500 Hz`。

需区分**一次 PI 运算的计算延迟**与**PI 运算的重复周期**：`FocRegu` 内部计数器用多个 `Clk` 周期完成乘法和结果更新，但其启动间隔由上述采样/FOC 脉冲链决定，不是由 PI 内部计数器直接决定。

#### 7.3.4 频率结论的适用范围

- 这条推导适用于所检查的 400 V RTL 和稳定运行状态。当前顶层的 `FocSwitch.CtrlMode` 硬连为 1（UV 增益调整时 `ModulateMode` 输出被拉低）；不能只凭 MCU 电流环模式参数推断实际采样模式。启动阶段、其他顶层变体或实际烧录文件不同，都可能改变运行行为。
- `FocRestartPulse` 可触发额外 FOC 运算；`iRevert` 可撤销一次先前的积分更新。方向性抗饱和或 PI 未使能时，积分值也可能保持或清零。因此 `312500 Hz` 是正常采样/PI 启动链的重复频率，不表示每次触发都必然留下一个有效积分增量。
- 若其他构建或运行路径选择非连续采样，`Sinc3Ctrl` 根据 `IuEn`/`IvEn` 使能采样，触发频率不能直接套用 `20 MHz / 64`；应结合相应调制模式、采样调度和实测脉冲确认。
- 模式 0 的 MCU Ki 公式除以 `312500`，与上述当前连续采样路径的推导一致。模式 1 则使用 `u32CurLoopFreq`；由于当前顶层的 `CtrlMode` 硬连为 1，使用该配置值作为有效积分频率前，应核对实际实现和触发脉冲节拍。

板上验证时，可用 SignalTap 同时观察 `IuDonePulse`、`FocStartPulse`、`CurtLoopStartPulse`、`DqScaleDonePulse`、`iRevert` 和抗饱和信号。正常连续模式下，连续两个 `IuDonePulse` 或 `DqScaleDonePulse` 之间应约为：

```text
384 个 120 MHz Clk 周期 = 3.2 μs
```

### 7.4 误差限幅、输出限幅与抗饱和

- MCU 配置 `IErrLim = TRQ_PU_TRANS(2000)`，即 200.0% 的扭矩标幺限值；当前配置下 `TRQ_PU=4096`，转换结果为 8192。正常分支在 [FocSwitch.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocSwitch.v#L329) 再左移一位，得到 PI 使用的 `iErrLimit`；UV 增益调试分支不加倍。
- 积分误差限幅作用于 `iErr`，比例项使用未限幅的 `Err`。
- PI 的比例加积分输出限制在 `-32767...32767`，之后还会经过解耦、反电动势补偿及母线电压限制。
- 电压限幅产生方向性抗积分饱和标志，使积分器在输出已饱和且误差方向会加重饱和时暂停累积，逻辑见 [Decouple.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/Decouple.v#L150) 和 [FocRegu.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocRegu.v#L183)。
- PWM 采样切换的指定条件下，`iRevert` 会撤回上一积分增量，见 [SvpwmCtrl.v](../../E550/Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/SVPWM/SvpwmCtrl.v#L48)。

MCU 虽将 `WindupCoeff` 写入配置映射，但 [WriteReg1.v](../../E550/Mars_Servo_FPGA/src/McuInterface/RWReg/WriteReg1.v#L267) 中对应的 FPGA 寄存器写入被注释，当前抗饱和路径使用的是上述限幅方向标志；不要把两者当成同一个机制。

## 8. 参数何时生效与现场核对

编码器 MTP 更新回调会重组 FPGA 电机初始化数据并调用电流环重配置，见 [PROC_Interaction.c](../../E550/Mars_Servo_SW/Application/Common/Source/MotorControl/ControlProcesses/PROC_Interaction.c#L671)。普通面板参数写接口只表明电机参数结构被更新，不能单独证明当下立即重新计算并下发 FPGA。现场判断还应确认具体更新调用路径。

建议按以下顺序核对现场值：

1. 记录固件版本、驱动器型号和电机型号。
2. 确认电机数据源，以及数据是否来自内置表、用户输入或编码器 MTP。
3. 读取 17.07、17.11、17.12、17.15、17.26、17.27 和 19.06；同时取得驱动器标准母线和电流环频率配置。
4. 按对应模式逐次执行整数运算，保留每一步的除法截断。
5. 对照 MCU 下发或 FPGA 读回的 `KpFoc`、`KiFoc`，并确认 UV 增益调试模式、限幅及抗饱和状态。

不要只根据系数百分比或单个 PI 寄存器值判断控制是否合适，也不要在未确认安全工况和生效机制时在线试调。
