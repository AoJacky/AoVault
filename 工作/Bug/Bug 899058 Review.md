### 惯量辨识流程
```mermaid
flowchart TD
    IDEL["IDEN_STS_IDEL<br/>锁存参数"] --> GRAV["IDEN_STS_GRAVITY<br/>重力辨识"] --> FRIC["IDEN_STS_FRIC<br/>摩擦辨识"] --> INERTIA["IDEN_STS_INERTIA<br/>惯量辨识"] --> END["IDEN_STS_END<br/>出结果"]
```

### 摩擦辨识

> 摩擦辨识只在上层 `IDEN_STS_FRIC` 内运行；重力结果 `n32BaseToqRef` 作为摩擦辨识的初始基准力矩。
> `N = n32FricCyclesPerToqStep = u32ExecFreq × FRIC_TOQ_STEP_INTERVAL_MS / 10 = 80`，即每 80 拍（10 ms）增加一个 0.1% 转矩台阶。
> u32ExecFreq 的单位是 0.1 kHz，这个变量的含义转矩每 10 ms 增加 0.1%



```mermaid
flowchart TD
    classDef st fill:#e8f0fe,stroke:#4285f4,stroke-width:2px
    classDef cond fill:#fff7e0,stroke:#f9ab00
    classDef fail fill:#fce8e6,stroke:#d93025,stroke-width:2px
    classDef out fill:#f3e8ff,stroke:#7b1fa2,stroke-width:2px

    ENTRY(["IDEN_STS_FRIC 进入<br/>LOADIDEN_bFriction()<br/>周期8kHz，125us"]) --> IDEL
    IDEL["FRIC_STS_IDEL<br/>T_ref = T_base，RampCnt = 0<br/>LOAD_CTRL_TRQ<br/>未到 500ms：保持"] -->|"bDelay(500ms) 到<br/>锁存起点转速"| POS

    POS["FRIC_STS_OFFSET_POS_ACC<br/>T_ref = T_base + Δ<br/>LOAD_CTRL_TRQ<br/>未起动且 Δ&lt;T_lmt：保持"] -->|"起动：abs(Δspd) &gt; 0.5rpm<br/>且 RiseCnt &gt; 6<br/>记录 T_pos，切 ZERO_SPD 模式"| MODE
    POS -->|"Δ ≥ T_lmt 且未起动"| FAIL

    MODE{"*pu16MoveMode != 0 ?"}
    MODE -->|"Alternate（否）"| D1
    MODE -->|"Incremental（是）<br/>T_neg = −T_pos<br/>跳过反向段"| D2

    subgraph ALT["Alternate 专属反向段"]
        direction TB
        D1["FRIC_STS_STILLNESS_DELAY1<br/>LOAD_CTRL_ZERO_SPD<br/>未停稳或延时未到：保持"] -->|"abs(spd) &lt; 10rpm 且 bDelay(500ms) 到<br/>T_base = n32CurToqFdbFlt<br/>重锁起点转速"| NEG
        NEG["FRIC_STS_OFFSET_NEG_ACC<br/>T_ref = T_base - Δ<br/>LOAD_CTRL_TRQ<br/>未起动且 Δ&lt;T_lmt：保持"] -->|"起动：abs(Δspd) &gt; 0.5rpm<br/>且 RiseCnt &gt; 6<br/>记录 T_neg，切 ZERO_SPD 模式"| D2
    end
    NEG -->|"Δ ≥ T_lmt 且未起动"| FAIL

    D2["FRIC_STS_STILLNESS_DELAY2<br/>LOAD_CTRL_ZERO_SPD<br/>未停稳或延时未到：保持"] -->|"abs(spd) &lt; 10rpm 且 bDelay(500ms) 到<br/>解算 G / F，锁存 T_base0"| BASE
    BASE["FRIC_STS_BASE_TORQUE<br/>T_ref = T_base0 ± Δ<br/>（朝 T_base 回归）<br/>LOAD_CTRL_TRQ<br/>未越过 T_base：保持"] -->|"T_ref 越过 T_base"| FEND
    FEND["FRIC_STS_END<br/>n32MeasuredGravity = T_base<br/>eFricSts = IDEL<br/>返回 TRUE"] --> NEXT(["→ IDEN_STS_INERTIA"])

    FAIL["IDEN_STS_FAIL<br/>IDEN_RUN_BLOCK<br/>StateFlag = IDEN_FAIL"] -->|"上层下一拍处理"| STOP["LOAD_CTRL_STOP<br/>eMachineSts = IDEN_STS_IDEL"]

    class ENTRY,NEXT out
    class IDEL,POS,D1,NEG,D2,BASE,FEND st
    class MODE cond
    class FAIL,STOP fail
```
