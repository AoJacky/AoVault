# 风险与待确认事项

> 内部资料：关联架构文档标注为社外秘；使用和分发范围须遵循原项目要求。

本表为基于本地文件的可追溯维护风险，不是全面代码审计或漏洞报告；严重性为本次文档工作的相对优先级。

## 主要风险

| 优先级 | 事项 | 证据与影响 | 建议 |
| --- | --- | --- | --- |
| 高 | 产品快照及构建环境未确认 | M3 `.cproject` 引用的定制 scatter 路径在当前 `00_src/02_Custom/00_SGD7` 下未发现；M2 类似路径也未发现。可能依赖其他工作区映射或缺失文件，尚未尝试构建。[M3 配置][cproject]、[定制目录][custom] | 核对原始工作区、变体及依赖后，在隔离环境复现构建。 |
| 高 | 实时 / 硬件变更尚无目标验证 | Scan 与微程序、伺服硬件接口关联；缺少测试环境与时序结果。[ScanA][scana] | 修改前确认设备安全、时序预算和硬件在环方案。 |
| 中 | Eclipse 工作区名称可能不一致 | M3 `.project` 声明工程名为 `04_SGD7S_M3`，构建位置使用 `03_SGD7S_M3`；可能依赖旧工作区或别名，实际影响待验证。[工程描述][project] | 导入前核对工作区名称与关联资源，不直接运行清理命令。 |
| 中 | 文档与源码的版本关系未知 | 架构文档为 2013 年草案，源码快照和产品发布版本未确认。[架构文档][design] | 比对正式发布基线、变体和文档修订。 |
| 中 | 长期维护的第三方依赖 | 随附 `zlib.h` 标识 1.2.5；实际链接情况和漏洞暴露面未验证。[zlib 头文件][zlib] | 建立依赖清单并对实际产品使用路径做版本与安全评估。 |
| 中 | 日文编码及资料限制 | 部分日文文件按 UTF-8 读取出现替换字符；架构文档标有社外秘。[资料目录][documents] | 确认原编码及授权范围，避免批量转码或对外分发。 |

## 技术债与性能

- 大文件示例：[PrmTblMercury.c][table] 约 918 KiB。其是否为生成表、实际职责及拆分收益未确认；仅以文件大小提示审查成本，不认定为缺陷。
- [Round 任务][round]包含等待、后台循环和 EEPROM 操作；最坏执行时间、与实时任务的干扰及现场性能均 **[TODO]**，不得仅凭源码判断超时。
- 扫描器截取了最多 60 条 `TODO` / `FIXME` / `HACK`，且包含编码显示不完整的注释；这不是完整数量或已确认缺陷清单。

## 安全与高变更区域

本次未做安全审计或秘密扫描，设备认证、更新完整性、调试端口及凭据管理 **[TODO]**。`Σ-7` 根目录不是 Git 仓库，无法从当前快照计算近 90 天高变更文件；不应把扫描输出的“无记录”解释为没有变更。修改高耦合硬件 / 任务路径前，应在取得基线和测试条件后开展变体、回归及时序验证。

## `[ASK USER]` 待确认事项

用户已被询问，下列事项暂未提供信息：

1. [ASK USER] 本次知识文档应覆盖哪些产品变体及发布配置。
2. [ASK USER] 是否存在完整源码、构建依赖和对应的版本管理仓库。
3. [ASK USER] 适用的 ARM / 微程序工具链版本、许可证和安全的硬件或仿真验证环境。

## 证据

- [M3 配置][cproject]、[工程描述][project]、[定制目录][custom]
- [架构文档][design]、[ScanA][scana]、[Round][round]
- [大文件样本][table]、[zlib 头文件][zlib]

[cproject]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.cproject
[project]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/10_Projects/00_Standard/04_SGD7S_M3/.project
[custom]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/02_Custom/00_SGD7
[design]: <../../../../../FPGA/Σ-7/Σ-7Document/900-130-147_Mercury_SW_Architecture_20130229.pdf>
[scana]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/ScanA/IntScanA.c
[round]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Round/Round.c
[table]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/02_Custom/00_SGD7/01_SGD7S_AP/PrmTblMercury.c
[zlib]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Driver/minizip/zlib/zlib.h
[documents]: ../../../../../FPGA/Σ-7/Σ-7Document
