# 代码库结构

> 内部资料：关联架构文档标注为社外秘；使用和分发范围须遵循原项目要求。

## 顶层目录

| 路径 | 已观察到的内容 |
| --- | --- |
| [Σ-7Document][docs] | Mercury 软件架构、JL-086 手册和通信等文档。 |
| [Σ-7Hardware][hardware] | 硬件规格、原理图等 PDF。 |
| [Σ-7Software][software] | Mercury 工程、微程序目录和本地工作区内容。 |
| [workspace.code-workspace][workspace] | 内部工作区只列出 `Σ-7Software`；外部 MultiSpace 工作区将整个 `Σ-7` 加入工作区。 |

`Σ-7` 根目录和直接子目录经 `git rev-parse` 检查均不是 Git 仓库；这不排除其他位置有正式仓库。

## 软件布局和入口

- `00_src/00_Bsp/JL086_bsp`：板级、外设和启动相关代码。
- `00_src/01_Standard`：`BaseControls`、`BaseSequences`、`Communications`、`Kernel`。
- `00_src/02_Custom/00_SGD7`：当前快照中的通用规格及 SGD7S-AP 定制代码。
- `10_Projects/00_Standard`：平台库和多个产品变体 Eclipse 工程。各工程的源文件由链接资源和排除列表决定。
- M3 示例的链接入口配置为 `MercuryMain`，其定义在 [MercuryMain.c][main]。另有 [微程序测试入口][microtest]；不要把它当作该产品镜像的主入口。
- `____MicroProgram` 是另一份微程序目录；与标准源码中微程序目录的关系及权威版本 [TODO]。

## 模块边界

| 边界 | 可观察到的职责 | 禁止跨界规则 |
| --- | --- | --- |
| BSP / Driver | 外设、存储和硬件访问接口。 | [TODO] 未找到完整的强制边界规范。 |
| Kernel | 启动、资源、Scan 任务及 Round 处理。 | 同上。 |
| BaseControls / BaseSequences | 基础伺服控制及序列相关实现。 | 同上。 |
| Communications | AP、M2、M3 等通信路径。 | 同上。 |
| Custom / Projects | 产品定制及构建组合。 | 同上；变体完整性待核实。 |

## 命名与组织

目录以标准模块、硬件支持和产品定制分组；文件名混用 `PascalCase`、缩写和历史命名。C 使用头文件和工程 include 路径，未发现可据此确定全局别名规则。

## 证据

- [外部多根工作区](../../../../../MultiSpace/05-New_FPGA.code-workspace)
- [内部工作区][workspace]
- [标准源码目录][standard]
- [M3 工程文件][cproject]、[入口][main]

[docs]: ../../../../../FPGA/Σ-7/Σ-7Document
[hardware]: ../../../../../FPGA/Σ-7/Σ-7Hardware
[software]: ../../../../../FPGA/Σ-7/Σ-7Software
[workspace]: ../../../../../FPGA/Σ-7/workspace.code-workspace
[standard]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard
[main]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MercuryMain.c
[cproject]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.cproject
[microtest]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MicroProgram/chessdeProject/SGD7S/MpgTstMain.c
