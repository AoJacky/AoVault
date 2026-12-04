# 编码约定

## 命名

| 对象 | 规范 | 例子 |
| --- | --- | --- |
| 模块和文件 | 模块名与文件名一致 | [err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v) |
| 端口 | 小写、下划线分隔，输入输出及低有效标识 | `i_reset_n`、`o_sys_err` |
| 参数和本地常量 | 大写 | `TIME_CNT_TARGET`，见 [intr_controller.v](../../../FPGA/FW_FPGA/src/module/intr_controller.v) |
| 内部信号 | 小写，按功能区分 | `err_sta0_latch`，见 [err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v) |

规范依据：[verilog编码规范.md](../../../FPGA/FW_FPGA/doc/verilog编码规范.md)。

## 格式、静态检查与模块引用

- 规范要求四空格缩进、每行不超过 100 字符，组合逻辑使用阻塞赋值、时序逻辑使用非阻塞赋值。
- [code_format.bat](../../../FPGA/FW_FPGA/script/code_format.bat) 配置 Verible 格式选项；`script\code_format.bat -check` 只检查。
- [lint_all.bat](../../../FPGA/FW_FPGA/script/verilator_lint/lint_all.bat) 使用 Verilator、目标文件列表及豁免规则；`script\verilator_lint\lint_all.bat -batch` 不等待按键。
- `.v` 文件的 LF 行尾由 [.gitattributes](../../../FPGA/FW_FPGA/.gitattributes) 指定。工程使用 QSF 文件列表及 Verilog `` `include``；无软件包导入排序或导出桶约定的证据。

## 错误与日志

RTL 的 [err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v) 将故障滤波、锁存并输出状态；[err_handler_sim.do](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_sim.do) 区分编译、仿真及测试失败退出码。全仓库统一日志格式和敏感信息脱敏约定：[TODO]。

## 测试约定

单元测试按模块目录组织，通常包括 `_tb.v` 或 `_tb.sv`、`_sim.do` 和 `_sim.bat`。复位、边界及随机测试是 [readme.md](../../../FPGA/FW_FPGA/readme.md) 的要求；覆盖率工具和阈值 [TODO]。参见 [测试脚本说明](../../../FPGA/FW_FPGA/doc/仿真和测试脚本说明.md)。

## 证据

- [Verilog 编码规范](../../../FPGA/FW_FPGA/doc/verilog编码规范.md)
- [格式化脚本](../../../FPGA/FW_FPGA/script/code_format.bat)
- [err_handler 测试台](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_tb.v)
