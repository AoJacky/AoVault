```
1. 400V/200V shared motor MTP handling. Speed/I2T/MTP format/Endat3 MTP tool
2. Motor parameter: d/q inductance, measurement method with FI
3. Is E3 E0 same hardware? EMC difference?
4. Is RED colored type available?
5. I2T value source?
6. FW-USM 1:
	(a) USM 06M-0KW5 / ST / MT. 
	(b) close loop control.  
	(c) protection: I2t.
7. FW-USM 2: full scope：
	(a) 15 motor types 
	(b) MTP supported 
	(c) MTP program tool - independent tool
```

---
```
FW-USM 1:
1. 样机"USM 06M-0KW5 / ST / MT"适配
	a. MCU接口和状态机（不包含MTP数据）——3~4d
	b. 绝对值系统多协议/多分辨率兼容设计——3d
	c. 多圈功能，报警，清除，兼容机制——3~4d
	d. 报警功能/清除（crc，timeout etc.）——2d
	e. 电机参数写入和调试（200V/400V电机同样的型号，转速不同）——2-3d
	f. I2T数据导入（过载倍数与驱动器的适配）——3d
2. close loop control——9d
	a. 速度波动问题
	b. 增量模式下，绝对位置不是从零开始
	c. debug模式下会死机
```
---
```
FW-USM 2:
1. 15 motor types测试——28d
2. MTP supported
	a. MCU R/W E2PROM IF——8d
	b. MTP data structure match task——solution need to be clarified  
	c. MTP Tool——solution need to be clarified
3. Build from Encoder
	a. 过载倍数兼容设计(USM-06 电机要和400V驱动和200V驱动同时匹配)——3~4d
	b. I2T 全数据导入——3d
```