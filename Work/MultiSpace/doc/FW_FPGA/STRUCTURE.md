# 代码结构

## 顶层目录

| 路径 | 用途及证据 |
| --- | --- |
| [src/common](../../../FPGA/FW_FPGA/src/common) | 跨模块复用的基础 RTL，例如滤波与上电复位。 |
| [src/module](../../../FPGA/FW_FPGA/src/module) | CPU 接口、故障处理、同步定时等功能模块。 |
| [prj/quartus](../../../FPGA/FW_FPGA/prj/quartus) | `jucu_01`、`macu_01`、`vecu_01` 工程、顶层、引脚及 IP 配置。 |
| [tb/unit](../../../FPGA/FW_FPGA/tb/unit) | 模块级 testbench、仿真脚本与启动脚本。 |
| [tb/debug](../../../FPGA/FW_FPGA/tb/debug) | 调试用 SystemVerilog testbench。 |
| [tb/integration](../../../FPGA/FW_FPGA/tb/integration) | 当前仅发现占位文件 `.gitkeep`。 |
| [script](../../../FPGA/FW_FPGA/script) | 构建、格式化、静态分析和测试入口。 |
| [doc](../../../FPGA/FW_FPGA/doc) | 设计规格、编码及脚本使用说明。 |
| [.github](../../../FPGA/FW_FPGA/.github) | 本地 Copilot 指令与技能。 |

## 顶层入口与选择

Quartus QSF 的 `TOP_LEVEL_ENTITY` 分别选择 [jucu_01](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)、[macu_01](../../../FPGA/FW_FPGA/prj/quartus/macu_01/macu_01.v) 和 [vecu_01](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.v)。[build_all.bat](../../../FPGA/FW_FPGA/script/quartus/build_all.bat) 是批量构建入口。

## 模块边界

`src/common` 存放可复用 RTL，`src/module` 存放功能 RTL，工程顶层负责实例化和连接，`tb/unit` 提供测试。各目录的禁止放置规则 [TODO]；不要仅凭目录推断强制依赖方向。

## 命名与组织

模块名一般对应文件名，功能代码按模块拆分；测试目录使用模块名，并以 `_tb`、`_sim` 区分测试台及运行脚本。具体命名以 [编码规范](../../../FPGA/FW_FPGA/doc/verilog编码规范.md) 和 [测试脚本说明](../../../FPGA/FW_FPGA/doc/仿真和测试脚本说明.md) 为准。RTL 使用 Verilog `` `include`` 引入工程宏；不存在软件式 import 别名约定的证据。

## 证据

- [jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)
- [CPU 接口](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)
- [err_handler 测试目录](../../../FPGA/FW_FPGA/tb/unit/err_handler)
