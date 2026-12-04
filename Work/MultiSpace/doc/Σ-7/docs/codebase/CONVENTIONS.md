# 编码与维护约定

> 内部资料：关联架构文档标注为社外秘；使用和分发范围须遵循原项目要求。

## 可观察的命名

| 对象 | 观察到的模式 | 示例 |
| --- | --- | --- |
| 文件 | 多为大小写混合并按功能命名。 | [MercuryMain.c][main]、[IntScanA.c][scana] |
| 函数 | 常用模块前缀及大小写混合。 | `MercuryMain`、`SysScanAInt`。 |
| 类型 / 宏 | 类型和宏常见大写及下划线。 | `AXIS_HANDLE`、`CSW_NETIF_M3_TYPE`。 |
| 状态数据 | 使用结构体 / 句柄和指针传递。 | [系统初始化][init]、[M3 接口][m3]。 |

以上是样本观察，不是已经证明在所有目录一致执行的强制规则。

## 格式、工具与编码

- 仓库根扫描未发现常见 lint / formatter 配置；特定变体的规则与执行命令 [TODO]。
- C 源文件的缩进、注释和命名存在历史风格；部分日文资料或注释不是 UTF-8，按 UTF-8 显示出现替换字符。修改前需确认具体文件原始编码，避免批量转码。
- [M3 工程配置][cproject]提供编译警告解析及编译选项，但不等同于单独 lint 工具。

## 头文件和模块

- 示例 C 文件使用 `#include` 引入公共类型、模块接口；搜索路径由 `.cproject` 的 include 配置提供。
- 跨产品的公共 API 边界、头文件顺序、内部导出约束 [TODO]；不要把一个变体的 include 列表假定为全局规则。

## 错误、日志与测试

- M3 初始化代码检查部分寄存器配置返回值并设置告警；Round 路径也可设置硬件相关告警。[M3 接口][m3]、[Round][round]
- 全局错误处理策略、日志格式、敏感数据脱敏规则 [TODO]；这些样本不足以证明完整策略。
- 微程序目录有 `Tst...` 函数和测试入口；全项目测试命名、mock 和覆盖率标准 [TODO]，见 [TESTING.md](TESTING.md)。

## 证据

- [入口][main]、[ScanA][scana]、[系统初始化][init]
- [M3 接口][m3]、[Round][round]、[M3 编译配置][cproject]

[main]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MercuryMain.c
[scana]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/ScanA/IntScanA.c
[init]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/Config/SystemConfigulation.c
[m3]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/M3TaskIfMain.c
[round]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Round/Round.c
[cproject]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.cproject
