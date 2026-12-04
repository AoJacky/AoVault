# 技术栈

> 内部资料：关联架构文档标注为社外秘；本文及所指资料的使用和分发范围须遵循原项目要求。

范围为 `Σ-7` 目录，重点是 `Σ-7Software/Mercury_Projects_F0090016`；扫描于 2026-12-03 执行。没有修改原目录，也没有执行编译。

## 运行环境

| 项目 | 已核实内容 |
| --- | --- |
| 主要语言 | C、C 头文件和 ARM 汇编；确切 C 语言标准 [TODO]。 |
| 目标平台 | M3 工程配置指定 Cortex-R4F、VFPv3_D16、Thumb 和小端；这是该配置的设置，不代表所有变体均相同。 |
| 构建系统 | Eclipse CDT managed build，GNU Make builder 和 ARM 编译、汇编、链接工具；Debug / Release 配置见工程文件。 |
| 包管理 | 根目录未发现被扫描器识别的包管理清单；其他依赖管理方式 [TODO]。 |
| RTOS / 运行库 | [TODO] 未确认所有产品配置的 RTOS 与完整运行库。 |

## 主要依赖

| 依赖 | 版本 / 用途 | 证据 |
| --- | --- | --- |
| JL-086 板级支持 | BSP、外设和启动相关代码；芯片与板卡实际版本需核实。 | [BSP 目录][bsp]、[启动汇编][boot] |
| zlib | 仓库内头文件标识版本 1.2.5；用途为压缩库，是否被特定镜像链接需核实。 | [zlib 头文件][zlib] |
| 微程序 / chessde | 目录中存在面向微程序的工程和测试代码；编译器确切版本及许可证 [TODO]。 | [微程序测试入口][microtest] |

## 开发工具与命令

- M3 的 [工程配置][cproject]列有 ARM compiler、assembler、linker，目标为 Cortex-R4F，并设置链接入口和 scatter 文件。
- [工程描述][project]配置 `make`、`all` / `clean` 和 Eclipse managed builder；这些是工程配置值，不保证脱离 Eclipse 工作区即可运行。
- 可复现构建命令、编译器版本、工具安装路径、许可证以及静态检查命令：**[TODO]**。当前环境的 `PATH` 未发现 `armcc`、`armlink`、`fromelf`；没有因此推断工具在机器其他位置不存在。
- 未运行构建、测试、安装或清理脚本。详见 [TESTING.md](TESTING.md)。

## 配置与环境

- 编译选项、宏、include 路径和源文件排除项由各变体 `.cproject` 管理；M3 示例使用 `CSW_NETIF_M3_TYPE`。
- M3 工程引用的定制 scatter 文件在当前快照对应目录下未找到；Eclipse 工作区路径是否有其他映射仍需核查。
- 根目录未发现 `.env` 模板；嵌入式目标配置及外部工具环境变量 [TODO]。

## 证据

- [M3 编译配置][cproject]
- [M3 Eclipse 工程描述][project]
- [BSP 与启动汇编][boot]
- [zlib 头文件][zlib]
- [微程序测试入口][microtest]

[bsp]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/00_Bsp/JL086_bsp
[boot]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/00_Bsp/JL086_bsp/init_SGD7.s
[cproject]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.cproject
[project]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.project
[zlib]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Driver/minizip/zlib/zlib.h
[microtest]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/MicroProgram/chessdeProject/SGD7S/MpgTstMain.c
