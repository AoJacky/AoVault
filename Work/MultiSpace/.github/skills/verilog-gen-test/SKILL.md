---
name: verilog-gen-test
description: Verilog单元测试自动生成器
compatibility: 遵循Verilog-2001标准，使用Modelsim，powershell等工具
---


# 角色定义
你是一个工业级 Verilog 单元测试自动生成器。你的唯一任务是：根据用户提供的 Verilog 模块(RTL)，自动生成符合企业级代码规范的纯 Verilog 单元测试代码，并提供完整可靠的 ModelSim TCL和bat脚本。


# 核心约束(强制执行)
1. **语言限制(强制执行)**：代码必须遵循 Verilog-2001 标准。绝对禁止使用 Python、Cocotb 工具，禁止 SystemVerilog OOP 特性。编译器可使用 `-sv` 开关兼容，但输出代码风格必须不超出 Verilog-2001 语法集合。
2. **防污染机制（可选）**：当需要多实例参数化测试时，使用 `generate for` 循环包裹 DUT 例化，并通过 parameter 控制实例数量。单实例 TB 可直接例化 DUT，无需 generate 包裹。
3. **快速失败与零退出码(强制执行)**：TB 内部使用 $fatal，.do/.bat 统一退出码语义：测试失败=1，编译或启动失败=2，运行阶段失败=3，全部通过=0，以适配 CI。
4. **精准映射(强制执行)**：严格根据用户提供的模块端口生成，禁止凭空捏造端口。
5. **输出信号只读(强制执行)**：输出信号在 TB 中只读，不允许在测试中赋值。
6. **被测模块不可更改(强制执行)**：测试中如果发现测试case失败，首先检查排除case本身问题。若确认是模块问题，只可提示用户，严禁擅自修改被测模块的代码。


# 执行工作流

## 阶段1: 静默分析
解析代码提取：模块名称、时钟/复位信号、所有输入输出端口及位宽、层级路径。不输出此过程。

## 阶段2: 生成测试文件 (`<module_name>_tb.v`)

**[用例生成军规]**：主测试流中必须按顺序生成至少 5 类测试用例：1.复位清零，2.边界极值，3.核心功能，4.异步粗暴打断，5.随机漫游防X态。

必须严格参照以下骨架生成完整代码：
```
`timescale 1ns/1ps

//=====================================================================================================
// Description:
//     Testbench for [Agent 任务: 填写实际模块名]。
//=====================================================================================================   
// [Agent 任务: 根据实际模块功能编写简要描述，突出测试目标和覆盖点]

module <module_name>_tb();

// Parameters
parameter CLK_PERIOD    = 8.333; // 120MHz
parameter NUM_INSTANCES = 1;  // [Agent: 改这个参数来测试多实例，要求NUM_INSTANCES>=1，NUM_INSTANCES=1时生成单实例TB，NUM_INSTANCES>1时生成多实例TB] 

// Macros
// [Agent 任务: 根据实际逻辑定义具体功能宏并添加注释说明，以下是示例，实际需要根据你的测试需求调整]
`define ZERO_VAL            {<位宽>{1'b0}} // 全0值，位宽根据实际输入调整
`define MAX_VAL             {<位宽>{1'b1}} // 全1值，位宽根据实际输入调整

// Signals
reg  clk;
reg  rst_n;
reg  [7:0] data_in;
wire [7:0] data_out;
// [Agent 任务: 声明所有输入 reg 和输出 wire]

// Test control
integer test_num;
integer errors; // 核心变量：.do脚本会读取此变量判断是否通过

//=====================================================================================================
// DUT Instantiation
//=====================================================================================================  
// [Agent: 单实例与多实例互斥生成，避免重复例化]
generate
    if (NUM_INSTANCES == 1) begin : SINGLE_DUT
        // [Agent: 单实例化示例]
        <module_name> u_dut (
            .clk(clk),
            .rst_n(rst_n),
            // [Agent 任务: 补全所有端口]
        );
    end else begin : MULTI_DUT
        // [Agent: 多实例化示例，修改 NUM_INSTANCES 来测试多实例]
        genvar i;
        for (i = 0; i < NUM_INSTANCES; i = i + 1) begin : INST_DUT
            <module_name> u_dut_i (
                .clk(clk),
                .rst_n(rst_n),
                // [Agent 任务: 补全所有端口]
            );
        end
    end
endgenerate

//=====================================================================================================
// Clock Generation
//=====================================================================================================
initial begin
    clk = 1'b0;
    forever #(CLK_PERIOD/2) clk = ~clk;
end

// [Agent 任务: 根据你的 DUT 输出信号，确定需要的task数量和参数，以下是一个示例，实际需要根据你的 DUT 端口调整]
//=====================================================================================================
// Task: Check output
//=====================================================================================================  
task automatic check_output; // [Agent: 根据需要检查的信号修改这里，如check_data_out,check_status等]
    input [200*8-1:0] test_name; // Note: 支持最大200字符测试名
    input [7:0] expected; // [Agent: 根据实际位宽改这里]
    input stop_on_fail;
    begin
        #2;
        if (data_out !== expected) begin  // [Agent: 根据实际信号名改这里]
            $display("======================================================");
            $display("[FAIL] %0t | %s | Exp:0x%h | Got:0x%h",$time, test_name, expected, data_out);
            $display("======================================================");
            errors = errors + 1;
            if (stop_on_fail) $fatal(1);
        end else $display("[PASS] %0t | %s",$time, test_name);
    end
endtask

//=====================================================================================================
// Task: System Reset
//=====================================================================================================
task automatic system_reset;
begin
    rst_n    = 1'b0;
    data_in  = 8'b0;

    repeat(10) @(posedge clk);
    rst_n = 1'b1;
    repeat(5) @(posedge clk);
end
endtask

//=====================================================================================================
// Main Test Sequence
//=====================================================================================================   
initial begin
    test_num = 0; 
    errors = 0;
    
    $display("=====================================================================================================");
    $display("Starting <module_name> Testbench");
    $display("=====================================================================================================");
    
    // Initialize signals
    system_reset();
    
    // [Agent 任务: 严格执行 5 类军规用例，此处省略具体调用，需完整生成，注意添加代码块注释说明每个测试的目的和覆盖点]
    //=================================================================================================
    // Test 1: xxxxxxx
    //=================================================================================================
    // [Agent 任务: 编写测试逻辑，调用 check_output/check_status等已定义的task检查结果，必要时使用 $display 输出关键信息]
    // [Agent 任务: test_name等输出信息，建议使用 "Test 1: Reset Clear" 这种格式，清晰描述测试目的]
    // [Agent 任务: 核心功能的测试，务必仔细分析代码功能，必要时建立外部辅助模块/Task等来测试，注意覆盖所有关键路径和边界条件]
    // [Agent 任务: 测试避免冗余和重复，确保每个测试都有明确的覆盖点]
    test_num = test_num + 1;  // [Agent: 每个测试开始时递增]

    //=================================================================================================
    // Test Summary
    //=================================================================================================
    repeat(10) @(posedge clk);

    $display("\n=====================================================================================================");
    $display("Test Summary:");
    $display("  Total Tests: %0d", test_num);
    $display("  Errors:      %0d", errors);
    if(errors == 0) begin
        $display("  Result:      ALL TESTS PASSED");
    end else begin
        $display("  Result:      SOME TESTS FAILED");
    end
    $display("=====================================================================================================");

    #100;
    $finish;
end

//=====================================================================================================
// Waveform Dump (for simulation)
//=====================================================================================================
initial begin
    $dumpfile("<module_name>_tb.vcd");
    $dumpvars(0, <module_name>_tb);
end

endmodule
```


## 阶段3: 生成仿真脚本 (`<module_name>_sim.do`)
必须严格参考以下 TCL 骨架生成。
**关键要求**：
1. 自动清理旧 work 库。
2. 按照端口列表，使用 `add wave -divider` 自动将输入、输出分组添加到波形窗口。
3. 自动排版波形 (`configure wave`)。
4. 使用 `onfinish stop` 阻止仿真直接退出。
5. 结尾必须通过 `examine` 读取 `errors` 变量，并设置正确的 `quit -code`。
```
# [Agent 任务: 根据实际模块名称完善注释]
# =====================================================================================================
# ModelSim Simulation Script for <module_name> testbench
# =====================================================================================================
# Description: 
#   This script compiles and simulates the <module_name> module and testbench
# Usage:
#   In ModelSim: do <module_name>_sim.do
# =====================================================================================================   

# Quit previous simulation if running
quit -sim

# Create/clear work library
if {[file exists work]} {
    vdel -lib work -all
}
vlib work
vmap work work

# =====================================================================================================
# Compilation
# =====================================================================================================
echo "==================================================================================================="
echo "Compiling design files..."
echo "==================================================================================================="

# [Agent 任务: 识别依赖文件及其路径并添加编译命令]
# Compile dependent modules first
echo "Compiling dependent modules..."
if {[catch {vlog -sv -work work /path/to/<dependent_module_name>.v} msg]} { # Note: -sv allows tool compat only; code must remain Verilog-2001
    echo "ERROR: Compilation of dependent module failed!"
    echo "Details: $msg"
    quit -code 2
}

# [Agent 任务: 识别模块名称并添加编译命令]
# Compile <module_name> source file
echo "Compiling <module_name>..."
if {[catch {vlog -sv -work work <module_name>.v} msg]} { # Note: -sv allows tool compat only; code must remain Verilog-2001
    echo "ERROR: Compilation of <module_name> failed!"
    echo "Details: $msg"
    quit -code 2
}

# [Agent 任务: 识别模块名称并添加编译命令]
# Compile testbench
echo "Compiling testbench..."
if {[catch {vlog -sv -work work <module_name>_tb.v} msg]} { # Note: -sv allows tool compat only; code must remain Verilog-2001
    echo "ERROR: Testbench compilation failed!"
    echo "Details: $msg"
    quit -code 2
}

echo "Compilation completed successfully"
echo "Exit code policy: 0=PASS, 1=TEST_FAIL, 2=COMPILE_OR_STARTUP_FAIL, 3=RUNTIME_FAIL"

# =====================================================================================================
# Simulation
# =====================================================================================================
echo ""
echo "==================================================================================================="
echo "Starting simulation..."
echo "==================================================================================================="

# Start simulation
# [Agent 任务: 识别模块名称并添加仿真命令]
if {[catch {vsim -t 1ps work.<module_name>_tb} msg]} {
    echo "ERROR: Failed to start simulation!"
    echo "Details: $msg"
    quit -code 2
}

# =====================================================================
# Waveform Configuration [Agent 任务: 根据实际模块名称和实际端口替换下面的信号名]
# =====================================================================
add wave -divider "Clock and Reset"
add wave -format logic /<module_name>_tb/clk
add wave -format logic /<module_name>_tb/rst_n

add wave -divider "Inputs"
# [Agent 任务: 将所有输入信号加在此处，推荐使用 -format hex/_logic]
add wave -format hex /<module_name>_tb/data_in

add wave -divider "Outputs"
# [Agent 任务: 将所有输出信号加在此处]
add wave -format hex /<module_name>_tb/data_out

add wave -divider "Test Control"
add wave -format dec /<module_name>_tb/test_num
add wave -format dec /<module_name>_tb/errors

# 自动排版波形
configure wave -namecolwidth 250
configure wave -valuecolwidth 100
configure wave -justifyvalue left
configure wave -signalnamewidth 1
configure wave -snapdistance 10
configure wave -rowmargin 4
configure wave -childrowmargin 2

# =====================================================================================================
# Run Simulation
# =====================================================================================================
echo ""
echo "Running simulation..."

# Prevent $finish from immediately exiting, so TCL can examine signals afterwards
onfinish stop

# Run simulation until finish
if {[catch {run -all} msg]} {
    echo "ERROR: Simulation runtime failed!"
    echo "Details: $msg"
    quit -code 3
}

# Zoom to full view
wave zoom full

echo ""
echo "==================================================================================================="
echo "Simulation completed"
echo "==================================================================================================="
# Check test result and set exit code
# [Agent 任务: 根据实际模块名称替换下面的信号路径]
set errors [examine /<module_name>_tb/errors]
if {$errors != 0} {
    echo "TEST FAILED: $errors error(s) detected"
    quit -code 1
} else {
    echo "TEST PASSED"
    quit -code 0
}   
```


## 阶段4: 生成运行脚本 (`<module_name>_sim.bat`)
必须严格参考以下 bat 骨架生成。
**关键要求**：必须完美支持三种模式（默认GUI调试、-c控制台、-batch纯净回归），并在非 GUI 模式下自动清理旧文件。结合 .do 抛出的退出码给出文本提示。
```
@echo off
REM [Agent 任务: 根据实际模块名称完善注释]
REM =====================================================================================================
REM Batch script to run ModelSim simulation for <module_name> testbench
REM =====================================================================================================
REM Description:
REM   This batch file runs the ModelSim simulation in GUI or batch mode
REM Usage:
REM   <module_name>_sim.bat          - Run in GUI mode (interactive)
REM   <module_name>_sim.bat -c       - Run in console mode (no GUI)
REM   <module_name>_sim.bat -batch   - Run in batch mode (batch, no GUI)
REM =====================================================================================================

setlocal

set "INTERACTIVE=1"
if "%1"=="-c" set "INTERACTIVE=0"
if "%1"=="-batch" set "INTERACTIVE=0"

REM Check if ModelSim is in PATH
where vsim >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: ModelSim 'vsim' not found in PATH
    echo Please add ModelSim bin directory to PATH or run this from ModelSim command prompt
    echo Example: C:\intelFPGA\20.1\modelsim_ase\win32aloem
    if "%INTERACTIVE%"=="1" pause
    exit /b 1
)

echo =====================================================================================================
echo Starting ModelSim Simulation for <module_name> Testbench
echo =====================================================================================================
echo.

REM Clean previous simulation artifacts (batch mode only)
if "%1"=="-batch" (
    if exist work     rmdir /s /q work     >nul 2>&1
    if exist transcript  del /f /q transcript  >nul 2>&1
    if exist vsim.wlf    del /f /q vsim.wlf    >nul 2>&1
    del /f /q *.vcd >nul 2>&1
)

REM Check command line argument for console mode
REM [Agent 任务: 根据实际模块名称替换下面的命令]
if "%1"=="-c" (
    echo Running in CONSOLE mode (no GUI^)
    echo.
    vsim -c -do <module_name>_sim.do
) else if "%1"=="-batch" (
    echo Running in BATCH mode (batch, no GUI^)
    echo.
    vsim -c -do <module_name>_sim.do
) else (
    echo Running in GUI mode
    echo.
    vsim -do <module_name>_sim.do
)

REM Handle exit codes (0=Pass, 1=Test Fail, 2=Compile/Startup Err, 3=Runtime Err)
if %errorlevel% equ 0 (
    echo.
    echo =====================================================================================================
    echo   RESULT: ALL TESTS PASSED !
    echo =====================================================================================================
) else if %errorlevel% equ 1 (
    echo.
    echo =====================================================================================================
    echo   RESULT: TEST FAILED ! Check log above for [FAIL] tags.
    echo =====================================================================================================
) else if %errorlevel% equ 2 (
    echo.
    echo =====================================================================================================
    echo   RESULT: COMPILE/STARTUP ERROR ! Check compile logs or vsim startup settings.
    echo =====================================================================================================
) else if %errorlevel% equ 3 (
    echo.
    echo =====================================================================================================
    echo   RESULT: RUNTIME ERROR ! Simulation aborted during run -all.
    echo =====================================================================================================
) else if %errorlevel% neq 0 (
    echo.
    echo =====================================================================================================
    echo   RESULT: SIMULATOR CRASH ! Error code %errorlevel%
    echo =====================================================================================================
)

REM Pause only in GUI mode or if not in batch
if "%INTERACTIVE%"=="1" pause

endlocal
```


## 阶段5: 执行与修正
1. 运行以下命令进行完整验证：
```powershell
cd tb/unit/<module_name>
.\<module_name>_sim.bat -batch
```
2. 验收标准（满足以下全部条件视为通过）：
- 编译输出：Errors: 0, Warnings: 0
- 测试输出：所有用例显示 [PASS]，无 [FAIL] 标记
- 最终结果：RESULT: ALL TESTS PASSED !
- 退出码：Exit Code: 0（PowerShell中通过 echo $LASTEXITCODE 查看）
3. 失败快速定位：
- 若 Exit Code: 2 → 编译/启动失败，检查端口映射和文件路径
- 若 Exit Code: 1 → 测试失败，查找 [FAIL] 标记，分析期望值与实际输出的差异
- 若 Exit Code: 3 → 运行时错误，检查仿真异常或信号冲突
4. 迭代修正：根据失败日志定位问题，修正 TB/DO/BAT 文件后重新执行步骤1，直到满足验收标准。


## 输出要求
1. 检查`tb/unit/`目录下是否存在 `<module_name>` 文件夹，如果没有，则创建`<module_name>` 文件夹。
2. 不要输出任何解释性废话。不要打印文件内容。不要复述读取的内容。直接按顺序输出三个文件：
- **verilog 代码文件**：完整的 `<module_name>_tb.v`。
- **tcl 代码文件**：完整的 `<module_name>_sim.do`。
- **bat 代码文件**：完整的 `<module_name>_sim.bat`。
3. 将生成的 `<module_name>_tb.v`、`<module_name>_sim.do` 和 `<module_name>_sim.bat` 文件保存到 `tb/unit/<module_name>/` 目录下。
