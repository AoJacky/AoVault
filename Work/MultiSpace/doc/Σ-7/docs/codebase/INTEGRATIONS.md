# 外部接口与集成

> 内部资料：关联架构文档标注为社外秘；使用和分发范围须遵循原项目要求。

## 接口清单

| 对象 | 类型 / 用途 | 鉴权与关键性 |
| --- | --- | --- |
| JL-086 及伺服硬件 | 外设、ASIC、微程序与控制数据接口。[初始化][init]、[ScanA][scana] | 鉴权不适用；具体硬件安全要求 [TODO]。 |
| MECHATROLINK M2 / M3 | 对应通信代码和工程变体；M3 路径初始化通信、命令和响应等组件。[M3][m3]、[M2][m2] | 支持的实际网络拓扑、认证和产品关键性 [TODO]。 |
| EEPROM / I2C | 初始化和后台读取 / 更新相关路径。[初始化][init]、[Round][round] | 数据一致性、掉电恢复和产品配置 [TODO]。 |
| USB | 存在 USB 功能驱动与消息接口源码；是否启用取决于产品构建。[BSP][bsp]、[USB 接口][usb] | 认证、接入方式及暴露面 [TODO]。 |

## 数据存储

EEPROM 访问通过相关驱动和 Round 路径出现；其具体分区、生命周期和写入保障未在本次核实。未据此推断存在传统服务器数据库或缓存。

## 凭据与保密

- 不将网络通信没有认证机制、仓库没有凭据或设备没有访问控制作为已证实结论；凭据来源、保存、轮换及设备访问策略均为 **[TODO]**。
- 本次不是漏洞扫描，也未执行密钥扫描。所附架构文档有内部使用标识，应按原保密范围处理。

## 故障与可观测性

- M3 初始化对部分失败返回码设置告警；Round 中存在 EEPROM 相关错误告警。[M3][m3]、[Round][round]
- 网络重试、超时、断链恢复、日志、指标和跟踪覆盖 [TODO]；不能仅凭目录名称断言其存在或不存在。

## 证据

- [系统初始化][init]、[ScanA][scana]
- [M3][m3]、[M2][m2]、[Round][round]
- [USB 接口][usb]、[BSP][bsp]

[init]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Boot/Config/SystemConfigulation.c
[scana]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/ScanA/IntScanA.c
[m3]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M3/M3TaskIfMain.c
[m2]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Communications/M2/M2TaskIfMain.c
[round]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Round/Round.c
[usb]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/01_Standard/Kernel/Driver/UsbFunctionIF.c
[bsp]: ../../../../../FPGA/Σ-7/Σ-7Software/Mercury_Projects_F0090016/00_src/00_Bsp/JL086_bsp
