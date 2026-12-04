# 测试与验证

> 内部资料：关联架构文档标注为社外秘；使用和分发范围须遵循原项目要求。

## 测试工具和命令

- [微程序测试入口][microtest]包含针对启动和周期处理的测试函数，并区分 `WIN32` 与 `ASIP_CC`；[指令测试源码][ixtest]包含多种指令测试函数。
- 完整测试框架、断言 / mock 库及版本、可复现运行命令和依赖 **[TODO]**。该测试入口含持续循环，不能直接假设其适合无人值守回归。
- 单元、集成、硬件在环及覆盖率命令均 **[TODO]**；[工程配置][project]里的 `make all` / `make clean` 为构建设置，不是已验证的测试命令。
- 本次未执行软件构建、测试、清理或硬件操作。

## 测试布局

现有可定位的测试样本位于 `Kernel/Boot/MicroProgram/chessdeProject/SGD7S` 及其 `include` 子目录；其与 `____MicroProgram` 副本的关系、其他变体测试入口及是否纳入当前产品构建 [TODO]。

## 范围矩阵

| 范围 | 已观察情况 | 未确认内容 |
| --- | --- | --- |
| 微程序函数 / 指令测试 | 存在测试入口和 `TstIxInst` 函数。 | 运行方式、期望结果与覆盖情况。 |
| 固件集成 | 存在变体工程和硬件接口源码。 | [TODO] 未找到经验证的自动化集成测试入口。 |
| 板级 / 端到端 | 硬件资料存在。 | [TODO] 测试设备、方法与结果。 |

## 隔离和质量

- `WIN32` 分支和微程序测试代码表明存在主机侧测试相关路径；不能据此认定完整硬件 mock、隔离保证或结果等同于实机。
- 覆盖率工具、阈值、当前覆盖率及不稳定测试 [TODO]。
- 代码、架构手册和硬件相关资料涉及实时控制，测试前需确定产品变体、设备安全和实际工具链。

## 证据

- [微程序测试入口][microtest]、[指令测试源码][ixtest]
- [M3 Eclipse 工程描述][project]
- [硬件资料目录][hardware]

[microtest]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MicroProgram/chessdeProject/SGD7S/MpgTstMain.c
[ixtest]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MicroProgram/chessdeProject/SGD7S/include/TstIxInst.c
[project]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.project
[hardware]: ../../../../../FPGA/Σ-7/Σ-7Hardware
