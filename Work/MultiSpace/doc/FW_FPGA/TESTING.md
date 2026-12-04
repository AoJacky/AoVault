# 测试

## 工具与命令

主流程使用 ModelSim / QuestaSim 的 `vlog`、`vsim` 与 Tcl `.do` 脚本；仓库文档未锁定统一仿真器版本。测试台使用 Verilog / SystemVerilog 中的自检逻辑；例如 `err_handler` 用 `errors` 计数，do 脚本据此返回退出码。

```bat
script\run_all_tests.bat
tb\unit\err_handler\err_handler_sim.bat -batch
script\verilator_lint\lint_all.bat -batch
```

单个测试入口接受 GUI、`-c`、`-batch` 等模式，见 [测试说明](../../../FPGA/FW_FPGA/doc/仿真和测试脚本说明.md)；[err_handler_sim.bat](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_sim.bat) 是具体例子。全量脚本递归查找 `tb/unit` 下的 `*_sim.bat`、传入 `-batch`、汇总通过和失败，并抑制单项输出。参见 [run_all_tests.bat](../../../FPGA/FW_FPGA/script/run_all_tests.bat)。

集成测试与覆盖率命令：[TODO]。

## 测试布局

`tb/unit` 当前有七个模块目录：`digio_interface`、`err_handler`、`fan_controller`、`pulse_divider`、`pulse_generator`、`senc_resolver` 和 `sync_timer`。`sync_timer` 使用 `.sv` 测试台。`tb/debug` 有调试测试台，`tb/integration` 当前只有 `.gitkeep`。

## 范围和隔离

| 范围 | 当前证据 | 说明 |
| --- | --- | --- |
| 单元 | 已有模块测试 | 例如 [err_handler_tb.v](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_tb.v) |
| 集成 | 尚未发现集成测试文件 | [tb/integration](../../../FPGA/FW_FPGA/tb/integration) 仅含占位文件 |
| 系统 / E2E | [TODO] | 未确认板级或系统级验证流程 |

`err_handler_sim.do` 重建 ModelSim `work` 库，编译依赖和 DUT；测试台驱动输入并检查输出。这不保证所有测试的隔离行为相同。证据：[err_handler_sim.do](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_sim.do)、[err_handler_tb.v](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_tb.v)。

## 覆盖率与质量

覆盖率工具、阈值、当前值及历史不稳定用例均为 [TODO]。本次仅检查脚本和文件，**未运行**测试、lint 或 Quartus 构建，因此不能推断通过状态。`src/module` 当前有 26 个 `.v` 文件，七个测试目录的数量不代表覆盖率。

## 证据

- [全量测试脚本](../../../FPGA/FW_FPGA/script/run_all_tests.bat)
- [err_handler 仿真脚本](../../../FPGA/FW_FPGA/tb/unit/err_handler/err_handler_sim.do)
- [sync_timer 仿真脚本](../../../FPGA/FW_FPGA/tb/unit/sync_timer/sync_timer_sim.do)
