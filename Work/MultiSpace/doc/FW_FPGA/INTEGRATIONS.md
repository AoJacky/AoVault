# 外部接口与集成

## 接口清单

| 接口 | 用途 | 认证 / 重要性 | 证据 |
| --- | --- | --- | --- |
| MCU 并行 FMC | CPU 对寄存器读写 | 认证不适用于此 RTL 接口；系统重要性 [TODO] | [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)、[cpu_interface.v](../../../FPGA/FW_FPGA/src/module/cpu_interface.v) |
| 串行编码器信号 | 顶层连接编码器接口 | 认证 / 系统重要性 [TODO] | [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)、[senc_interface.v](../../../FPGA/FW_FPGA/src/module/senc_interface.v) |
| ΣΔ ADC 信号 | 声明采样输入和时钟输出；当前模块没有活动逻辑 | 系统重要性 [TODO] | [sdad_interface.v](../../../FPGA/FW_FPGA/src/module/sdad_interface.v) |
| CPU 中断 | 顶层将中断信号连接到 CPU 管脚 | 认证不适用；系统重要性 [TODO] | [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)、[intr_controller.v](../../../FPGA/FW_FPGA/src/module/intr_controller.v) |

## 数据存储与凭据

本次查看的 RTL 接口中未识别数据库、缓存或服务端认证系统；这不是全仓库安全审计。[TODO] 团队是否有外部配置存储、凭据管理或烧录密钥流程。

## 可靠性与失败行为

`err_handler` 对故障输入滤波并锁存，提供系统错误输出；这不等同于网络重试或熔断。[TODO] 各硬件链路超时、重试和恢复策略需按模块核实。证据：[err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v)。

## 可观测性

CPU 接口接收错误状态及其他状态用于读取，中断模块提供输出；仿真脚本输出结果。生产遥测、持久日志及跟踪系统 [TODO]。证据：[cpu_interface.v](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)、[err_handler_sim.do](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_sim.do)。

## 证据

- [设计规格](../../../FPGA/FW_FPGA/doc/FPGA%20design%20spec.docx)
- [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)
- [CPU 接口](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)
