# 系统架构

## 架构与约束

项目采用由 Quartus 顶层组合多个功能 RTL 模块的硬件结构，而非软件服务分层。[jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)实例化时钟、CPU 接口、异常、同步及其他模块。[设计规格](../../../FPGA/FW_FPGA/doc/FPGA%20design%20spec.docx)提出寄存器配置、CPU 并行访问及伺服接口等目标；是否全部实现须逐项验证。

## 代表性数据流

1. `FPGA_CLK` 进入 `sys_clk_manager`；模块使用 PLL 输出时钟及上电复位。见 [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v) 和 [sys_clk_manager.v](../../../FPGA/FW_FPGA/src/module/sys_clk_manager.v)。
2. MCU 的 `FMC_NE1`、`FMC_NWE`、`FMC_NOE` 与 `FMC_DA` 接入 `cpu_interface`。见 [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)。
3. `cpu_interface` 实例化 `parallel_bus_ctrl_x2` 和读写寄存器映射。见 [cpu_interface.v](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)。
4. 写寄存器输出连接同步、错误及其他模块；状态输入通过读寄存器映射返回 CPU。见 [cpu_interface.v](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)。
5. `err_handler` 汇总故障状态，顶层连接系统状态；`intr_controller` 产生中断输出。见 [err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v)、[jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)。

## 模块职责

| 模块 | 可观察到的职责 | 证据 |
| --- | --- | --- |
| 时钟与复位 | PLL 时钟和上电复位 | [sys_clk_manager.v](../../../FPGA/FW_FPGA/src/module/sys_clk_manager.v) |
| CPU 接口 | 并行总线、读写寄存器映射 | [cpu_interface.v](../../../FPGA/FW_FPGA/src/module/cpu_interface.v) |
| 故障处理 | 输入滤波、状态锁存与系统错误输出 | [err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v) |
| 中断控制 | 按同步、事件及配置寄存器生成中断 | [intr_controller.v](../../../FPGA/FW_FPGA/src/module/intr_controller.v) |
| ΣΔ 接口 | 已定义端口，但当前实现只有注释代码 | [sdad_interface.v](../../../FPGA/FW_FPGA/src/module/sdad_interface.v) |

跨模块禁止依赖规则：[TODO]。

## 复用模式

- `err_handler` 两次实例化 `one_bit_win`，对硬件短路输入进行滤波：[err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v)。
- `project_defines.vh` 中宏控制可选功能，如风扇控制：[jucu project_defines.vh](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/project_defines.vh)。

## 架构风险

QSF 引用若干不存在的源文件，实际构建影响尚未执行验证；ΣΔ 接口缺少活动逻辑。详见 [CONCERNS.md](CONCERNS.md)。

## 证据

- [设计规格](../../../FPGA/FW_FPGA/doc/FPGA%20design%20spec.docx)
- [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)
- [CPU 接口](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)
