# 技术栈

## 运行与构建

| 项目 | 实际情况 | 证据 |
| --- | --- | --- |
| 主要语言 | 可综合 RTL 主要为 Verilog；项目规范要求 Verilog-2001，部分测试使用 SystemVerilog。 | [编码规范](../../../FPGA/FW_FPGA/doc/verilog编码规范.md)、[sync_timer 仿真脚本](../../../FPGA/FW_FPGA/tb/unit/sync_timer/sync_timer_sim.do) |
| 运行平台 | Intel Cyclone 10 LP FPGA；`jucu_01` 使用 `10CL025YU256I7G`，`vecu_01` 使用 `10CL016YU256I7G`。 | [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf)、[vecu QSF](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.qsf) |
| 工程系统 | 三个 Quartus 工程，分别选择同名顶层实体；QSF 记录 Quartus 20.1.1。 | [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf)、[macu QSF](../../../FPGA/FW_FPGA/prj/quartus/macu_01/macu_01.qsf)、[vecu QSF](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.qsf) |
| RTL 包管理 | [TODO] 未发现 RTL 包管理清单；QSF 显式列出源文件、SDC 和 QIP。 | [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf) |

## 生产依赖

`sys_clk_manager` 实例化 `sys_pll` 与 `power_on_reset`；工程引用 PLL QIP。PLL 的实现依赖 Quartus 工程和 IP 文件；部署工具实际版本 [TODO]。

证据：[sys_clk_manager.v](../../../FPGA/FW_FPGA/src/module/sys_clk_manager.v)、[jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf)。

## 开发工具与命令

| 工具 | 用途 | 证据 |
| --- | --- | --- |
| Quartus `quartus_sh` | Tcl 工程构建 | [构建说明](../../../FPGA/FW_FPGA/doc/功能脚本使用方法.md) |
| ModelSim / QuestaSim | 编译及运行测试 | [测试说明](../../../FPGA/FW_FPGA/doc/仿真和测试脚本说明.md) |
| Verilator 与 MSYS2 Bash | RTL 静态检查 | [lint_all.bat](../../../FPGA/FW_FPGA/script/verilator_lint/lint_all.bat) |
| Verible | 格式检查和格式化 | [code_format.bat](../../../FPGA/FW_FPGA/script/code_format.bat) |

以下命令从仓库根目录执行；构建和仿真会产生或覆盖工具输出，运行前应检查各脚本。

```bat
script\quartus\build_all.bat
script\run_all_tests.bat
script\verilator_lint\lint_all.bat -batch
script\code_format.bat -check
```

## 环境与配置

- 引脚与工程源文件由 QSF 指定；时序约束由 SDC 指定，功能宏由各工程头文件控制。见 [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf) 和 [project_defines.vh](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/project_defines.vh)。
- 代码格式化脚本读取可选的 `CODE_FORMAT_NO_PAUSE`；全量 lint 脚本指定本机 MSYS2 路径。见 [code_format.bat](../../../FPGA/FW_FPGA/script/code_format.bat) 和 [lint_all.bat](../../../FPGA/FW_FPGA/script/verilator_lint/lint_all.bat)。
- 环境变量完整清单及各工具支持的版本范围：[TODO]。

## 证据

- [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf)
- [Verilog 编码规范](../../../FPGA/FW_FPGA/doc/verilog编码规范.md)
- [功能脚本说明](../../../FPGA/FW_FPGA/doc/功能脚本使用方法.md)
