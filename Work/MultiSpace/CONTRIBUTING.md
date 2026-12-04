# Mars Workspace Coding Standards

This document defines the coding standards for the firmware and FPGA codebases in this
workspace. It is derived from the existing conventions in Mars_Servo_SW and Mars_Servo_FPGA,
with external guidance used only to sharpen rules that are already visible in the code.

## 1. Scope

These standards apply to:

- Mars_Servo_SW firmware sources, headers, build scripts, and tests
- Mars_Servo_FPGA RTL sources and related hardware support files
- New documentation added alongside either codebase

The workspace contains legacy and newer code written in different eras. The primary rule is:
match the local file's style before applying any cross-project preference.

## 2. General Rules

- Favor small, targeted changes over broad reformatting.
- Preserve public APIs, register maps, protocol names, and hardware-facing identifiers unless
  a task explicitly requires changing them.
- Keep one logical change per commit and make review diffs easy to scan.
- Remove dead code only when you can prove it is unused and not part of a build-variant path.
- Avoid magic numbers. Name protocol values, limits, masks, and timing constants.
- Keep source files ASCII unless an existing file already requires another encoding.
- End files with a trailing newline.

## 3. Local Consistency Rule

This codebase is not stylistically uniform. Do not rewrite an entire file just to impose a new
global format.

- If a touched C file uses 2-space indentation, keep 2 spaces in that file.
- If a touched C file uses 4-space indentation, keep 4 spaces in that file.
- If a touched file uses Doxygen block comments, continue using them in that file.
- If a touched RTL file uses aligned tabular port lists and declarations, preserve that layout.
- Restrict formatting edits to the lines required for the behavior change.

For new files, use the default conventions in Sections 4 through 7.

## 4. C And Header Standards

### 4.1 Naming

- Use the existing module prefix in exported identifiers.
- Public functions should follow the existing module-oriented style such as `MainStart`,
  `MainMibBuild`, `SerialOpen`, or `PDR_Init`.
- Public structs, enums, and typedef-like project types should preserve the established prefix
  scheme already used in the firmware, for example `TMain`, `EMainState`, `FRxDataCallback`.
- Local variables should keep the established type-hint prefixes already common in the codebase,
  such as `pt`, `pc`, `puc`, `ul`, `n`, `b`, and `ae`, when working in legacy firmware areas.
- Do not introduce new inconsistent naming schemes into existing modules.
- Macros, compile-time switches, and constants use upper snake case, for example
  `MAIN_C_NAME_MAX_LEN`, `LOG_ERROR`, and `DEBUG_BUILD_NUMBER`.

### 4.2 Formatting

- Use K&R brace placement for functions and control flow unless the surrounding file clearly uses
  a different layout.
- Put one space after control keywords: `if (...)`, `while (...)`, `switch (...)`.
- Keep function calls without a space before `(`.
- For multi-line parameter lists, place one parameter per line and align continuation lines with
  the existing file style.
- Prefer one declaration per line unless a compact grouped declaration is already established in
  the surrounding code.
- Keep blank lines between major logical blocks, not between every statement.

### 4.3 Includes

- Group includes in the local file's existing order.
- Keep platform, framework, and subsystem includes grouped consistently.
- Add a short reason comment only when the include choice is non-obvious.

### 4.4 Comments And Documentation

- Use Doxygen-compatible comments for public headers, exported functions, and complex subsystem
  interfaces.
- File headers should describe purpose, not repeat the filename only.
- Inline comments must explain intent, assumptions, or hardware constraints.
- Avoid comments that restate the code mechanically.
- Keep banner-style section separators only where a file already uses them.

### 4.5 Error Handling

- Check return values from calls that can fail, especially hardware, protocol, allocation,
  and command/response interfaces.
- Log failures with enough context to diagnose the failing operation.
- Clean up resources before returning on failure paths.
- Prefer explicit comparisons over implicit truthiness when dealing with status or numeric values.

### 4.6 Headers

- New headers must use include guards.
- Do not introduce new guard names with reserved double-underscore forms.
- Do not place storage definitions in headers unless the build model explicitly requires it.
- Keep declarations in headers and definitions in source files.

## 5. FPGA RTL Standards

### 5.1 Naming

- Preserve externally meaningful hardware names taken from schematics, MCU interfaces, encoder
  signals, and board pins.
- Module names may remain in the existing mixed CamelCase style used by the project, such as
  `PmsmCtrlTop_Mars`, `FocTop`, and `McuInterface`.
- Signal names should remain descriptive and stable across hierarchy boundaries.
- Active-low signals should use the existing `_n` convention where applicable.
- Parameters and compile-time constants should be descriptive and uppercase when they act as
  constants.

### 5.2 Formatting

- Keep one port per line in module declarations when the interface is non-trivial.
- Preserve aligned port, signal, and assignment columns within a block when the file already uses
  tabular alignment.
- Keep preprocessor directives left-aligned.
- Use explicit widths for literals when width matters.
- Use `begin` and `end` for wrapped procedural blocks.
- Do not reflow large legacy port lists unless the task requires touching that area.

### 5.3 RTL Structure

- Prefer named port connections for new instantiations.
- Keep declarations explicit; do not rely on implicit nets.
- Separate combinational and sequential intent clearly in new or heavily modified logic.
- Use non-blocking assignments in clocked logic and blocking assignments in combinational logic.
- Always define default behavior in `case` statements and combinational next-state logic.
- Avoid introducing `#delay`, `casex`, or other synthesis-risky shortcuts in design RTL.

### 5.4 Comments

- Use short section comments to separate major datapath, control, interface, and fault-handling
  regions.
- Comment non-obvious timing assumptions, reset behavior, scaling factors, and hardware workarounds.
- Prefer concise `//` comments in RTL.

## 6. Documentation Standards

- Markdown should use clear headings and short paragraphs.
- Keep documentation specific to this workspace rather than generic template text.
- For build, test, and debug instructions, prefer concrete commands and paths.
- When documenting hardware constraints, include the source of truth if it is known.

## 7. Testing And Verification

- Firmware changes should be validated with the narrowest available build or test target before a
  broader rebuild.
- RTL changes should be validated with the narrowest available synthesis, simulation, or build step
  that exercises the touched block.
- Do not mix functional changes with broad cleanup unless the cleanup is necessary to make the
  change safe.

## 8. Current Inconsistencies To Watch

The current codebase contains real style differences. These are not bugs by themselves, but new
changes should avoid making them worse.

- C file headers currently use both older Baldor Doxygen banners and newer ABB comment banners.
- C indentation varies by subsystem.
- Legacy headers include reserved guard names such as double-underscore forms; keep existing ones
  stable, but do not create new ones.
- RTL naming varies between interface-driven hardware names and more abstract module-local names.
- Legacy RTL formatting relies heavily on visual alignment; careless edits make these files much
  harder to review.

## 9. Review Checklist

Before merging, confirm the following:

- Names match the local module and subsystem vocabulary.
- Formatting matches the touched file.
- Comments explain why, not only what.
- Error paths and default cases are explicit.
- Constants and widths are named or stated clearly.
- Validation was run at the narrowest useful scope.

## 10. Source Baseline Used For This Guide

Representative files reviewed while deriving this guide:

- Mars_Servo_SW/Application/Common/Include/main.h
- Mars_Servo_SW/Application/Common/Source/MML/System.c
- Mars_Servo_SW/Application/Common/Source/MML/APIFuncs.c
- Mars_Servo_SW/Application/Common/Source/Serial/serial.c
- Mars_Servo_SW/Application/Common/Source/PROFINET/Profidrive/PDR_Profidrive.c
- Mars_Servo_FPGA/src/Top/E550_Mars_top/PmsmCtrlTop_Mars.v
- Mars_Servo_FPGA/src/MotorCtrl/LoopControl/CurLoop/FOC/FocTop.v
- Mars_Servo_FPGA/src/McuInterface/RWReg/McuInterface.v

If the project deliberately standardizes further in the future, update this document first, then
apply changes incrementally by subsystem rather than by workspace-wide reformatting.