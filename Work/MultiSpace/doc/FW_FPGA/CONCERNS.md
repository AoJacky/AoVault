# 已发现的关注点

## 优先关注

| 优先级 | 事实与潜在影响 | 建议 | 证据 |
| --- | --- | --- | --- |
| 高 | 三个 QSF 均引用当前工作树不存在的 RTL 文件：jucu 8 处、macu 8 处、vecu 1 处。构建可能受影响；本次未执行 Quartus 验证。 | 先确定应恢复文件还是清理旧引用，再做完整构建。 | [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf)、[macu QSF](../../../FPGA/FW_FPGA/prj/quartus/macu_01/macu_01.qsf)、[vecu QSF](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.qsf) |
| 高 | `sdad_interface` 声明了 ADC 数据和时钟端口，但模块体内唯一逻辑块被注释；与设计规格的 ΣΔ 接口目标有差距。 | 确认该版本是否有意占位，再规划实现与验证。 | [sdad_interface.v](../../../FPGA/FW_FPGA/src/module/sdad_interface.v)、[设计规格](../../../FPGA/FW_FPGA/doc/FPGA%20design%20spec.docx) |
| 中 | `tb/integration` 目前只有占位文件，未见集成测试；不能由此断定其他系统验证不存在。 | 确认板级与集成测试责任及范围。 | [tb/integration](../../../FPGA/FW_FPGA/tb/integration) |
| 低 | README 使用 `code-format.bat`，实际脚本名称是 `code_format.bat`；照前者运行可能找不到文件。 | 后续同步文档命令名。 | [readme.md](../../../FPGA/FW_FPGA/readme.md)、[code_format.bat](../../../FPGA/FW_FPGA/script/code_format.bat) |

## 技术债

QSF 失效引用包括 `serial_encoder_interface.v` 和 `parallel_bus_ctrl.v`；其来源及是否已经被替代 [TODO]。源文件列表漂移可能妨碍重现构建；勿直接删除引用，先确认版本与设计意图。

## 安全

[TODO] 本次未进行安全审计，无法判断安全风险、访问控制或密钥管理的完整性。硬件故障状态有 [err_handler.v](../../../FPGA/FW_FPGA/src/module/err_handler.v)，但不能据此推断整体安全保障。

## 性能与规模

[TODO] 尚无时序分析、资源占用或实测性能数据；不能将设计规格的 CPU 总线频率目标视为实测结果。参考 [设计规格](../../../FPGA/FW_FPGA/doc/FPGA%20design%20spec.docx) 与 [jucu 时序约束](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.sdc)。

## 高变更区域

从仓库根目录执行 `git log --since="90 days ago" --format= --name-only -- src prj script tb`，按路径计数：截至 2026-12-03，[jucu 顶层](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.v)出现 9 次，[vecu 顶层](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.v)出现 8 次，[CPU 接口](../../../FPGA/FW_FPGA/src/module/cpu_interface.v)出现 7 次。计数是提交触及次数而非缺陷率；修改时宜核对三种工程配置和相关测试。

## 待团队确认

1. [ASK USER] ΣΔ 模块当前无活动逻辑是有意占位，还是本版本应实现采样功能？用户本次答复：暂不确定。
2. [ASK USER] QSF 缺失源文件是可清理的旧引用，还是需要恢复的依赖？用户本次答复：暂不确定。
3. [ASK USER] 板级和集成测试由哪些流程承担，仓库是否需要纳入自动化集成测试？用户本次答复：暂不确定。

## 证据

- [jucu QSF](../../../FPGA/FW_FPGA/prj/quartus/jucu_01/jucu_01.qsf)
- [macu QSF](../../../FPGA/FW_FPGA/prj/quartus/macu_01/macu_01.qsf)
- [vecu QSF](../../../FPGA/FW_FPGA/prj/quartus/vecu_01/vecu_01.qsf)
- [ΣΔ 模块](../../../FPGA/FW_FPGA/src/module/sdad_interface.v)
- [README](../../../FPGA/FW_FPGA/readme.md)
