# 架构

> 内部资料：关联架构文档标注为社外秘；使用和分发范围须遵循原项目要求。

## 架构风格与意图

所附 [Mercury 软件架构文档][design]描述 Σ-7S / Σ-7W 伺服驱动软件、模块划分、任务和硬件接口；该资料是 2013 年草案，不应直接视为本快照的最终实现。现有源码可观察到按硬件支持、公共内核、控制、通信和产品定制组织的嵌入式固件，并含 Scan 中断与 Round 循环。

约束包括 Cortex-R4F 目标配置、产品变体编译开关、硬件寄存器及周期任务；实时截止时间、各变体的精确周期和硬件版本 [TODO]。

## 已追踪的主要流程

1. M3 工程将 `MercuryMain` 指定为链接入口；这不证明所有镜像的复位启动路径相同。[工程配置][cproject]
2. `MercuryMain` 初始化外设、创建轴资源、调用系统初始化，并在非 `_VC_DEBUG_` 条件下进入 Round 任务。[入口][main]
3. `SysInitMain` 中可见通信、伺服资源、硬件驱动及 Scan 相关初始化；实际路径受编译条件控制。[系统初始化][init]
4. `IntScanA` 在相应编译分支中调用 `SysScanAInt`，后者读取微程序周期数据并处理轴资源。[ScanA][scana]
5. ScanB 代码按轴调用 `BpiScanBMain`；M3 初始化函数组合通信、命令、响应、运动和寄存器组件。[ScanB][scanb]、[M3 接口][m3]
6. Round 循环处理后台工作并包含 EEPROM、告警等调用。[Round][round]

这些是有源码支持的局部调用关系，不表示已验证所有编译变体、调用周期或完整运动控制闭环。

## 职责与模式

| 区域 | 已观察职责 | 不应承担的职责 |
| --- | --- | --- |
| BSP / Driver | 硬件及设备访问。 | [TODO] 无足够证据断言强制禁止项。 |
| Kernel / Scan / Round | 初始化、资源、周期和后台处理。 | 同上。 |
| BaseControls | 基础控制数据与位置等模块初始化。 | 同上。 |
| Communications / M3 | 通信组件及伺服接口初始化。 | 同上。 |

- **轴句柄 / 资源聚合**：入口通过 `InitializeAxisGlobals` 获取 `AXIS_HANDLE`，供初始化与任务使用。[入口][main]
- **编译期变体**：M3 工程宏及源码条件编译选择不同路径。[工程配置][cproject]、[ScanA][scana]
- **中断和后台循环**：Scan 与 Round 分工可从对应函数观察到；调度边界与最坏执行时间需实测。

## 风险

- 多变体依赖不同编译宏和工作区映射，单一源码路径不能代表所有镜像。
- 微程序、硬件访问和周期控制相互依赖；缺少目标构建和硬件验证时，不宜推断实时性能或安全性。

## 证据

- [设计意图文档][design]
- [入口][main]、[系统初始化][init]
- [ScanA][scana]、[ScanB][scanb]、[Round][round]
- [M3 接口][m3]、[构建配置][cproject]

[design]: <../../../../../FPGA/Σ-7/Σ-7Document/900-130-147_Mercury_SW_Architecture_20130229.pdf>
[main]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MercuryMain.c
[init]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/Config/SystemConfigulation.c
[scana]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/ScanA/IntScanA.c
[scanb]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/ScanB/IntScanB.c
[round]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Round/Round.c
[m3]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/M3TaskIfMain.c
[cproject]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.cproject
