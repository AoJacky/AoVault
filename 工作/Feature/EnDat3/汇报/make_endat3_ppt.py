# -*- coding: utf-8 -*-
"""
Generate the EnDat3 development report PPT template.
Run:  python make_endat3_ppt.py
"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------
FONT = "Microsoft YaHei"
C_PRIMARY = RGBColor(0x1F, 0x3A, 0x5F)
C_ACCENT = RGBColor(0x2E, 0x86, 0xC1)
C_ACCENT2 = RGBColor(0xE6, 0x7E, 0x22)
C_TEXT = RGBColor(0x22, 0x22, 0x22)
C_MUTED = RGBColor(0x66, 0x66, 0x66)
C_LIGHT = RGBColor(0xF2, 0xF4, 0xF7)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_GREEN = RGBColor(0x27, 0xAE, 0x60)
C_RED = RGBColor(0xC0, 0x39, 0x2B)

SW, SH = 13.333, 7.5


def set_font(run, size, bold=False, color=C_TEXT, italic=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = OxmlElement("a:ea")
        rPr.append(ea)
    ea.set("typeface", FONT)


def add_text(slide, left, top, width, height, text, size=18, bold=False,
             color=C_TEXT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
             line_spacing=1.15):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    set_font(r, size, bold, color)
    return tb


def add_bullets(slide, left, top, width, height, items, size=18,
                color=C_TEXT, space_after=6, line_spacing=1.12):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    first = True
    for item in items:
        if isinstance(item, str):
            level, text = 0, item
        else:
            level, text = item
        level = int(level)
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.level = level
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(int(Inches(0.28 + 0.30 * level))))
        pPr.set("indent", str(int(-Inches(0.22))))
        bu = OxmlElement("a:buChar")
        bu.set("char", "•" if level == 0 else "–")
        pPr.append(bu)
        r = p.add_run()
        r.text = text
        set_font(r, size - (2 if level else 0), False, color)
    return tb


def add_title_bar(slide, title, kicker=None):
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SW), Inches(0.95))
    band.fill.solid()
    band.fill.fore_color.rgb = C_PRIMARY
    band.line.fill.background()
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(0.95), Inches(SW), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = C_ACCENT
    line.line.fill.background()
    add_text(slide, 0.55, 0.20, 12.2, 0.60, title, 26, True, C_WHITE,
             anchor=MSO_ANCHOR.MIDDLE)
    if kicker:
        add_text(slide, 0.55, 1.18, 12.2, 0.32, kicker, 12, False, C_MUTED)


def add_footer(slide, page, total=None):
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(7.06),
                                  Inches(12.23), Inches(0.012))
    line.fill.solid()
    line.fill.fore_color.rgb = RGBColor(0xD5, 0xDB, 0xE3)
    line.line.fill.background()
    add_text(slide, 0.55, 7.12, 8.0, 0.25,
             "E550 Mars Servo  |  EnDat3 编码器集成开发  |  2026-11", 9, False, C_MUTED)
    add_text(slide, 11.9, 7.12, 0.9, 0.25,
             f"{page}" if total is None else f"{page}/{total}", 9, False, C_MUTED,
             align=PP_ALIGN.RIGHT)


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def new_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def add_section_slide(prs, number, title, subtitle=""):
    slide = new_slide(prs)
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SW), Inches(SH))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_PRIMARY
    bg.line.fill.background()
    add_text(slide, 1.0, 1.7, 2.0, 1.2, number, 72, True, C_ACCENT)
    add_text(slide, 1.0, 3.0, 10.8, 0.9, title, 34, True, C_WHITE)
    if subtitle:
        add_text(slide, 1.0, 3.95, 10.8, 0.6, subtitle, 18, False, RGBColor(0xC9, 0xD6, 0xE3))
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.0), Inches(4.75),
                                  Inches(2.2), Inches(0.06))
    line.fill.solid()
    line.fill.fore_color.rgb = C_ACCENT2
    line.line.fill.background()
    return slide


def add_cover(prs, title, subtitle, presenter, date):
    slide = new_slide(prs)
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SW), Inches(SH))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_PRIMARY
    bg.line.fill.background()

    b1 = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(9.8), 0, Inches(3.53), Inches(0.10))
    b1.fill.solid(); b1.fill.fore_color.rgb = C_ACCENT; b1.line.fill.background()
    b2 = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(7.35), Inches(13.333), Inches(0.15))
    b2.fill.solid(); b2.fill.fore_color.rgb = C_ACCENT; b2.line.fill.background()

    add_text(slide, 0.9, 1.15, 11.5, 0.45, "E550 MARS SERVO  |  ENCODER FEATURE", 14, True,
             RGBColor(0x9F, 0xC5, 0xE8))
    add_text(slide, 0.9, 1.75, 11.5, 1.6, title, 38, True, C_WHITE)
    add_text(slide, 0.9, 3.35, 11.5, 0.8, subtitle, 20, False, RGBColor(0xD6, 0xE6, 0xF5))
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.95), Inches(4.35),
                                  Inches(2.4), Inches(0.06))
    line.fill.solid(); line.fill.fore_color.rgb = C_ACCENT2; line.line.fill.background()

    add_text(slide, 0.95, 5.55, 5.0, 0.35, f"汇报人：{presenter}", 14, False,
             RGBColor(0xC9, 0xD6, 0xE3))
    add_text(slide, 0.95, 5.95, 5.0, 0.35, f"日期：{date}", 14, False,
             RGBColor(0xC9, 0xD6, 0xE3))
    add_text(slide, 0.95, 6.35, 8.0, 0.35, "版本：V0.1  |  阶段一：单圈 23bit 位置/速度", 12, False,
             RGBColor(0x9F, 0xC5, 0xE8))
    return slide


def add_table(slide, left, top, width, height, headers, rows, col_widths=None,
              header_fill=C_PRIMARY, body_size=12, header_size=12):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(left), Inches(top),
                                   Inches(width), Inches(height))
    table = shape.table
    if col_widths:
        for i, w in enumerate(col_widths):
            table.columns[i].width = Inches(w)
    for c, h in enumerate(headers):
        cell = table.cell(0, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_fill
        cell.margin_left = Inches(0.06)
        cell.margin_right = Inches(0.06)
        cell.margin_top = Inches(0.03)
        cell.margin_bottom = Inches(0.03)
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = h
        set_font(r, header_size, True, C_WHITE)
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = C_WHITE if r_idx % 2 else C_LIGHT
            cell.margin_left = Inches(0.06)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c_idx == 0 else PP_ALIGN.CENTER
            r = p.add_run(); r.text = str(val)
            color = C_TEXT
            if str(val).strip() in ("✅", "通过", "OK"):
                color = C_GREEN
            elif str(val).strip() in ("⚠️", "待确认", "TBD"):
                color = C_ACCENT2
            elif str(val).strip() in ("❌", "失败"):
                color = C_RED
            set_font(r, body_size, False, color)
    return table


def add_two_col(slide, left, top, width, height, left_title, left_items,
                right_title, right_items, size=15):
    gap = 0.35
    col_w = (width - gap) / 2
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top),
                                  Inches(col_w), Inches(height))
    card.fill.solid(); card.fill.fore_color.rgb = C_LIGHT; card.line.fill.background()
    add_text(slide, left + 0.25, top + 0.18, col_w - 0.5, 0.35, left_title, 17, True, C_PRIMARY)
    add_bullets(slide, left + 0.25, top + 0.62, col_w - 0.5, height - 0.8, left_items, size)
    rx = left + col_w + gap
    card2 = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(rx), Inches(top),
                                   Inches(col_w), Inches(height))
    card2.fill.solid(); card2.fill.fore_color.rgb = C_LIGHT; card2.line.fill.background()
    add_text(slide, rx + 0.25, top + 0.18, col_w - 0.5, 0.35, right_title, 17, True, C_PRIMARY)
    add_bullets(slide, rx + 0.25, top + 0.62, col_w - 0.5, height - 0.8, right_items, size)


def add_arch_diagram(slide):
    fpga = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(1.45),
                                  Inches(6.0), Inches(5.25))
    fpga.fill.solid(); fpga.fill.fore_color.rgb = C_LIGHT; fpga.line.color.rgb = C_PRIMARY
    fpga.line.width = Pt(1.2)
    add_text(slide, 0.8, 1.58, 4.0, 0.35, "FPGA  (Mars)", 18, True, C_PRIMARY)
    add_text(slide, 0.8, 1.92, 5.4, 0.30, "Cyclone 10 LP 10CL025YU256I7G", 10, False, C_MUTED)

    blocks = [
        (0.85, 2.35, 5.35, 0.65, "EnDat3 Master  (e3_master_basic_top)"),
        (0.85, 3.15, 5.35, 0.65, "Response Parser  (e3_rsp_parser_32, CRC8)"),
        (0.85, 3.95, 5.35, 0.65, "EncoderSwitch  +  143bit Async FIFO"),
        (0.85, 4.75, 5.35, 0.65, "EncDeltaCalu / SpeedCalc  (120MHz)"),
    ]
    for x, y, w, h, label in blocks:
        s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y),
                                   Inches(w), Inches(h))
        s.fill.solid(); s.fill.fore_color.rgb = C_WHITE; s.line.color.rgb = C_ACCENT
        add_text(slide, x + 0.15, y + 0.08, w - 0.3, h - 0.16, label, 13, True, C_TEXT,
                 anchor=MSO_ANCHOR.MIDDLE)

    mcu = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.05), Inches(1.45),
                                 Inches(5.7), Inches(5.25))
    mcu.fill.solid(); mcu.fill.fore_color.rgb = C_LIGHT; mcu.line.color.rgb = C_PRIMARY
    mcu.line.width = Pt(1.2)
    add_text(slide, 7.3, 1.58, 4.0, 0.35, "MCU  (E550 EC/PN)", 18, True, C_PRIMARY)
    add_text(slide, 7.3, 1.92, 5.1, 0.30, "ENC framework  +  thin EnDat3 adapter", 10, False, C_MUTED)

    mcu_blocks = [
        (7.35, 2.35, 5.1, 0.65, "ENC.c  protocol dispatch / data movement"),
        (7.35, 3.15, 5.1, 0.65, "ENC_Endat3.c/h  (pure state machine)"),
        (7.35, 3.95, 5.1, 0.65, "ENC_Feedback / ENC_Fault / ENC_IF"),
        (7.35, 4.75, 5.1, 0.65, "FPGA.h / FPGA_Desc.h register interface"),
    ]
    for x, y, w, h, label in mcu_blocks:
        s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y),
                                   Inches(w), Inches(h))
        s.fill.solid(); s.fill.fore_color.rgb = C_WHITE; s.line.color.rgb = C_ACCENT
        add_text(slide, x + 0.15, y + 0.08, w - 0.3, h - 0.16, label, 13, True, C_TEXT,
                 anchor=MSO_ANCHOR.MIDDLE)

    a1 = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(6.25), Inches(4.25),
                                    Inches(7.35), Inches(4.25))
    a1.line.color.rgb = C_ACCENT2; a1.line.width = Pt(2.2)
    add_text(slide, 6.20, 3.82, 1.3, 0.38, "位置/状态", 10, True, C_ACCENT2, align=PP_ALIGN.CENTER)

    a2 = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(7.35), Inches(5.15),
                                    Inches(6.25), Inches(5.15))
    a2.line.color.rgb = C_GREEN; a2.line.width = Pt(2.2)
    add_text(slide, 6.20, 5.22, 1.3, 0.38, "bit15 / 配置", 10, True, C_GREEN, align=PP_ALIGN.CENTER)


def add_kpi_row(slide, items, top=1.55, left=0.55, width=12.23, height=1.0):
    n = len(items)
    gap = 0.18
    w = (width - gap * (n - 1)) / n
    for i, (value, label, color) in enumerate(items):
        x = left + i * (w + gap)
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(top),
                                      Inches(w), Inches(height))
        card.fill.solid(); card.fill.fore_color.rgb = C_LIGHT; card.line.fill.background()
        add_text(slide, x + 0.15, top + 0.12, w - 0.3, 0.45, value, 24, True, color,
                 align=PP_ALIGN.CENTER)
        add_text(slide, x + 0.15, top + 0.60, w - 0.3, 0.30, label, 11, False, C_MUTED,
                 align=PP_ALIGN.CENTER)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build(path):
    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)

    # 1 cover
    s = add_cover(prs, "EnDat3 编码器集成开发汇报",
                  "阶段一：单圈 23bit 位置 / 速度链路打通",
                  "________", "2026-11")
    add_notes(s, "开场：本次汇报覆盖 EnDat3 在 E550 Mars 平台上的 FPGA + MCU 集成，"
                 "重点说明阶段一（单圈 23bit）的方案、关键问题、验证结果和下一步计划。")

    # 2 agenda
    s = new_slide(prs)
    add_title_bar(s, "目录", "Agenda")
    agenda = [
        ("01", "项目背景与目标", "为什么做、阶段一目标与约束"),
        ("02", "总体方案", "FPGA + MCU 分层与关键决策"),
        ("03", "FPGA 实现", "协议核、双协议切换、CDC、时钟"),
        ("04", "MCU 实现", "ENC 框架、EnDat3 状态机、参数链路"),
        ("05", "关键问题与解决", "INIT、bit15、时序、测速尖峰"),
        ("06", "验证结果", "位置、速度、角度、故障"),
        ("07", "资源与时序", "LE / DSP / Memory / STA"),
        ("08", "风险与计划", "当前限制、阶段二与下一步"),
    ]
    for i, (num, title, desc) in enumerate(agenda):
        col = i % 2
        row = i // 2
        x = 0.75 + col * 6.2
        y = 1.55 + row * 1.22
        add_text(s, x, y, 0.75, 0.55, num, 24, True, C_ACCENT)
        add_text(s, x + 0.8, y - 0.02, 4.9, 0.40, title, 18, True, C_TEXT)
        add_text(s, x + 0.8, y + 0.35, 4.9, 0.32, desc, 11, False, C_MUTED)
    add_footer(s, 2)
    add_notes(s, "按 8 个部分展开：背景、总体方案、FPGA、MCU、关键问题、验证、资源时序、风险计划。")

    # 3 background section
    s = add_section_slide(prs, "01", "项目背景与目标", "Why EnDat3, and what Phase 1 must deliver")
    add_notes(s, "进入第一部分：项目背景与阶段一目标。")

    s = new_slide(prs)
    add_title_bar(s, "项目背景与阶段一目标", "Background & Phase-1 scope")
    add_two_col(s, 0.55, 1.45, 12.23, 5.35,
                "背景",
                [
                    "E550 Mars 平台需要支持 EnDat3 绝对值编码器",
                    "现有协议：ServoSense / SmartAbs / AbsEncoder",
                    "EnDat3 由 HEIDENHAIN IP 实现，FPGA 侧新增协议通道",
                    "MCU 侧必须复用现有 ENC 框架，避免影响存量协议",
                ],
                "阶段一目标",
                [
                    "单圈 23bit 绝对位置（32bit HPF 截断到 23bit）",
                    "位置 / 速度 / 机械角 / 电角度可用",
                    "故障检测：CRC、超时、协议不匹配",
                    "参数可选择 Protocol=2、Type=7",
                    "不改动 SmartAbs / ServoSense 行为",
                ], size=15)
    add_footer(s, 4)

    # 4 constraints
    s = new_slide(prs)
    add_title_bar(s, "关键约束与设计决策", "Constraints & decisions")
    add_table(s, 0.55, 1.45, 12.23, 3.4,
              ["维度", "约束 / 决策", "原因"],
              [
                  ["协议位置", "FPGA 实现协议栈，MCU 只做薄适配", "复用 HEIDENHAIN IP，降低 MCU 风险"],
                  ["位置单位", "统一 23bit，ENCRES=23", "复用现有 SpeedScl / PosSpdCoef"],
                  ["绝对模式", "单圈、Rotary", "阶段一不支持多圈"],
                  ["编码器速率", "12.5MHz 固定", "编码器侧固定 Baud"],
                  ["时钟", "clk_sys=100MHz, clk_rxtx=150MHz", "兼顾 PHY 采样分辨率与 timing margin"],
                  ["协议选择", "MCU 下发 i_enc_request_control[15]", "FPGA 不再强制 EnDat3"],
              ],
              col_widths=[2.2, 5.4, 4.63], body_size=11, header_size=11)
    add_text(s, 0.55, 5.05, 12.2, 0.35, "阶段一最小落地范围", 16, True, C_PRIMARY)
    add_bullets(s, 0.55, 5.45, 12.2, 1.3, [
        "FPGA：EnDat3 通道 + 23bit 位置 + CRC/超时状态",
        "MCU：ENC_PROTOCOL_ENDAT3 + ENC_TYPE_ENDAT3_STABS_23BIT + ENC_Endat3.c/h",
        "参数：EncoderResolution=2^23，AbsoluteSystemSelection=Rotary",
    ], size=14)
    add_footer(s, 5)

    # 5 architecture
    s = new_slide(prs)
    add_title_bar(s, "总体方案架构", "FPGA + MCU layered architecture")
    add_arch_diagram(s)
    add_text(s, 0.55, 6.55, 12.2, 0.35,
             "数据流：FPGA 位置/状态 → EncoderSwitch/FIFO → 120MHz 系统域 → MCU ENC → 用户单位位置/速度",
             10, False, C_MUTED)
    add_footer(s, 6)
    add_notes(s, "强调两点：1) EnDat3 协议在 FPGA 内完成；2) MCU 只读取统一反馈寄存器，"
                 "通过 ENC_Endat3 状态机做启动/故障管理。协议选择 bit15 由 MCU 下发。")

    # 6 FPGA section
    s = add_section_slide(prs, "02", "FPGA 实现", "Protocol core, dual-path switch, CDC and clocks")
    add_notes(s, "第二部分：FPGA 侧实现。")

    s = new_slide(prs)
    add_title_bar(s, "FPGA 实现（1）：协议核与响应解析", "EnDat3 master + parser")
    add_bullets(s, 0.55, 1.55, 6.0, 4.9, [
        "e3_master_basic_top：HEIDENHAIN EnDat3 master 封装",
        ("1", "PHY：Manchester 收发，150MHz 采样"),
        ("1", "FSM：请求/响应、HPF/LPH/LPF 帧"),
        "e3_rsp_parser_32：32bit 响应解析",
        ("1", "HPF：位置/多圈/状态/CRC"),
        ("1", "LPH / LPF：状态、FID、背景响应"),
        ("1", "CRC8：poly 0xA7，bit_reverse"),
        "请求码 0x09，watchdog 40µs",
    ], size=15)
    add_kpi_row(s, [("0x09", "请求码", C_ACCENT), ("40µs", "Watchdog", C_ACCENT),
                    ("12.5MHz", "编码器 Baud", C_ACCENT)], top=1.55, left=6.9, width=5.85, height=1.15)
    add_text(s, 6.9, 3.05, 5.85, 0.35, "位置输出", 16, True, C_PRIMARY)
    add_bullets(s, 6.9, 3.45, 5.85, 2.3, [
        "HPF：hpf_st[31:0]（32bit 位置）",
        "FPGA 取 hpf_st[31:9] → 23bit 单圈位置",
        "多圈：hpf_mt（阶段一为 0）",
        "状态：hpf_status / CRC error",
    ], size=14)
    add_text(s, 6.9, 5.9, 5.85, 0.45,
             "注：32bit 位置截断为 23bit，是为了复用现有 23bit 速度/位置标定。",
             10, False, C_ACCENT2)
    add_footer(s, 8)

    s = new_slide(prs)
    add_title_bar(s, "FPGA 实现（2）：双协议切换与跨时钟域", "EncoderSwitch + async FIFO")
    add_bullets(s, 0.55, 1.55, 6.0, 4.9, [
        "EncoderTop：AbsEncoder + EnDat3 双路例化",
        "EncoderSwitch：协议 mux + 143bit 异步 FIFO",
        ("1", "写侧：clk_sys 100MHz"),
        ("1", "读侧：Clk 120MHz"),
        ("1", "每帧单次读 + 数据保持"),
        "i_use_endat3 分别 2FF 同步到两个时钟域",
        "避免连续读 FIFO 造成位置/CRC 错位",
    ], size=15)
    add_two_col(s, 6.9, 1.55, 5.85, 4.55,
                "时钟域",
                [
                    "120MHz：控制环 / FIFO 读侧",
                    "100MHz：EnDat3 FSM / parser / FIFO 写侧",
                    "150MHz：Manchester PHY",
                ],
                "关键点",
                [
                    "协议切换不重启 FPGA",
                    "FIFO 每帧只 pop 一次",
                    "输出数据保持到下一帧",
                ], size=13)
    add_footer(s, 9)

    s = new_slide(prs)
    add_title_bar(s, "FPGA 实现（3）：时钟方案", "150MHz PHY / 12.5MHz encoder baud")
    add_table(s, 0.55, 1.45, 7.4, 3.6,
              ["时钟 / 参数", "值", "用途"],
              [
                  ["ClkIn", "50MHz", "主 PLL / EnDat3 PLL 参考"],
                  ["clk_sys", "100MHz", "EnDat3 FSM / parser / FIFO 写"],
                  ["clk_rxtx", "150MHz", "Manchester PHY 采样"],
                  ["cfg_clkdiv", "12", "150 / 12 = 12.5MHz"],
                  ["cfg_dec_0..3", "6 / 13 / 14 / 20", "short / long 解码窗口"],
                  ["cfg_wd_timeout", "4000", "40µs @100MHz"],
              ],
              col_widths=[2.0, 2.0, 3.4], body_size=11, header_size=11)
    add_text(s, 8.25, 1.55, 4.5, 0.35, "为什么选 150MHz", 16, True, C_PRIMARY)
    add_bullets(s, 8.25, 1.95, 4.5, 3.4, [
        "100MHz：采样点少，PHY error 偏多",
        "200MHz：采样点多，但 Cyclone 10 LP timing 余量小",
        "150MHz：折中，12.5MHz Baud 不变",
        "dec 窗口覆盖 short≈12、long≈18",
    ], size=13)
    add_text(s, 0.55, 5.35, 12.2, 0.8,
             "结论：在不改变编码器 12.5MHz 波特率的前提下，提高 PHY 采样分辨率，"
             "同时保留可接受的时序余量。", 14, True, C_ACCENT2)
    add_footer(s, 10)

    # 7 MCU section
    s = add_section_slide(prs, "03", "MCU 实现", "Thin adapter, state machine, parameter & feedback chain")
    add_notes(s, "第三部分：MCU 侧实现。")

    s = new_slide(prs)
    add_title_bar(s, "MCU 实现（1）：软件架构", "ENC framework + ENC_Endat3")
    add_bullets(s, 0.55, 1.55, 6.0, 4.9, [
        "ENC.c：协议分发 + FPGA 寄存器搬运",
        "ENC_Endat3.c/h：纯协议状态机",
        ("1", "不包含 ENC.h / FPGA.h"),
        ("1", "不直接访问 T_ENC"),
        ("1", "只依赖 STD_Types.h"),
        "ENC_Fault.c / ENC_IF.c / ENC_Feedback.c：增加 EnDat3 分支",
        "只新增 2 个文件，CMake 自动收集",
    ], size=15)
    add_two_col(s, 6.9, 1.55, 5.85, 4.55,
                "输入 / 输出",
                [
                    "T_EncEndat3Input：State / Error / ClearReq",
                    "T_EncEndat3Output：FeedbackEnable",
                    "ENC_Endat3_Init / Process / Reset",
                ],
                "ENC.c 只做",
                [
                    "读 FPGA_tGetEncState / EncErr",
                    "调用 ENC_Endat3_Process",
                    "写回 bFlagInitFeedbackEnable",
                ], size=13)
    add_footer(s, 12)

    s = new_slide(prs)
    add_title_bar(s, "MCU 实现（2）：EnDat3 状态机", "INIT → OP → FAULT")
    states = [("INIT", "启动延迟 100ms", 3.0), ("OP", "反馈使能 / 状态解码", 6.1), ("FAULT", "等待清故障", 9.2)]
    for name, desc, x in states:
        box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.0),
                                 Inches(2.3), Inches(1.1))
        box.fill.solid(); box.fill.fore_color.rgb = C_PRIMARY if name != "FAULT" else C_RED
        box.line.fill.background()
        add_text(s, x, 2.12, 2.3, 0.45, name, 18, True, C_WHITE, align=PP_ALIGN.CENTER)
        add_text(s, x, 2.55, 2.3, 0.35, desc, 10, False, RGBColor(0xD6, 0xE6, 0xF5),
                 align=PP_ALIGN.CENTER)
    for x1, x2 in [(5.3, 6.1), (8.4, 9.2)]:
        a = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(2.55),
                                   Inches(x2), Inches(2.55))
        a.line.color.rgb = C_ACCENT; a.line.width = Pt(2.0)
    a = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(10.35), Inches(3.1),
                               Inches(10.35), Inches(3.7))
    a.line.color.rgb = C_ACCENT; a.line.width = Pt(1.5)
    a = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(9.2), Inches(3.7),
                               Inches(4.15), Inches(3.7))
    a.line.color.rgb = C_ACCENT; a.line.width = Pt(1.5)
    a = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(4.15), Inches(3.7),
                               Inches(4.15), Inches(3.1))
    a.line.color.rgb = C_ACCENT; a.line.width = Pt(1.5)
    add_text(s, 9.3, 3.42, 2.0, 0.28, "清故障请求", 9, False, C_MUTED)
    add_bullets(s, 0.55, 4.35, 12.2, 2.0, [
        "OP：解码 EncState / EncErr，检测超时 / CRC / 通信错误",
        "FAULT：屏蔽反馈，等待上层清故障；清故障后重新走 INIT",
        "INIT：100ms 启动延迟，覆盖 FPGA/PHY 稳定时间",
    ], size=14)
    add_footer(s, 13)

    s = new_slide(prs)
    add_title_bar(s, "MCU 实现（3）：参数与位置/速度链路", "Parameter mapping and feedback chain")
    add_table(s, 0.55, 1.45, 7.2, 3.5,
              ["参数 / 变量", "值 / 说明"],
              [
                  ["EncoderProtocolSelection", "2 = EnDat3"],
                  ["EncoderType", "7 = EnDat3 单圈 23bit"],
                  ["EncoderResolution", "8,388,608 (2^23)"],
                  ["AbsoluteSystemSelection", "1 = Rotary"],
                  ["SpeedScl", "1,966,080"],
                  ["PosSpdCoef", "保持不变（23bit 单位）"],
              ],
              col_widths=[3.0, 4.2], body_size=11, header_size=11)
    add_text(s, 8.05, 1.5, 4.7, 0.35, "位置链路", 16, True, C_PRIMARY)
    add_bullets(s, 8.05, 1.9, 4.7, 3.6, [
        "FPGA PosMotorEnc → FPGA_n32GetEncPos()",
        "u32SingleTurnPos = 0..8,388,607",
        "ENC_FBK_vAbsRotaryModeHandler()",
        "n32EncoderuserFb = 用户单位位置",
        "速度：FPGA SpdFdb → 100ms 窗口平均",
    ], size=12)
    add_text(s, 0.55, 5.3, 12.2, 0.8,
             "注意：n32EncoderuserFb 会受电子齿轮、进给常数、位置范围限制、回零/反馈偏移影响；"
             "调试时需同时看 u32SingleTurnPos 与这些配置。", 12, False, C_ACCENT2)
    add_footer(s, 14)

    # 8 problems section
    s = add_section_slide(prs, "04", "关键问题与解决", "Four issues found during bring-up")
    add_notes(s, "第四部分：调试过程中遇到的四个关键问题。")

    s = new_slide(prs)
    add_title_bar(s, "关键问题 1：系统卡在 INIT", "bFlagReadEncE2RomDone")
    add_two_col(s, 0.55, 1.45, 12.23, 4.3,
                "现象 / 原因",
                [
                    "系统上电后一直停留在 INIT",
                    "ENC_bIsReadRomDone() 等待 bFlagReadEncE2RomDone",
                    "EnDat3 没有 EEPROM/ID 读取流程，标志永远不置位",
                ],
                "解决 / 结果",
                [
                    "EnDat3 初始化时置 bFlagReadEncE2RomDone = TRUE",
                    "ENC_bIsReadRomDone() 对 EnDat3 直接返回 TRUE",
                    "系统正常离开 INIT，位置/速度链路启动",
                ], size=14)
    add_text(s, 0.55, 6.0, 12.2, 0.6,
             "经验：协议薄适配层必须显式满足公共框架的初始化完成条件，不能假设所有协议都有 ROM 读取流程。",
             12, False, C_ACCENT2)
    add_footer(s, 16)

    s = new_slide(prs)
    add_title_bar(s, "关键问题 2：bit15 初始化顺序", "FPGA 不进入 EnDat3，无位置/无测速")
    add_bullets(s, 0.55, 1.55, 6.0, 4.9, [
        "FPGA 不再强制 i_enc_request_control[15]",
        "MCU 在 ENC_vInit 里写 bit15",
        "但 ENC_vInit 早于 FPGA_vInit",
        "FPGA_vInit 的 memset 把 tCtrlCommand 清零",
        "结果：bit15=0 → 一直走 AbsEncoder",
    ], size=15)
    add_two_col(s, 6.9, 1.55, 5.85, 4.55,
                "错误位置",
                ["ENC_vInit()", "写入后被 FPGA_vInit() 覆盖"],
                "正确位置",
                ["ENC_vMainFunction()", "在 FPGA_vFastUpdateOut 之前执行", "条件：Protocol=ENDAT3 且 Type=ENDAT3"], size=13)
    add_text(s, 0.55, 6.1, 12.2, 0.5,
             "代码：T_EncReqCmd.bit.Endat3Sel = CFG_bIsEncTypeInProtoSel(...) ? 1 : 0;",
             11, True, C_PRIMARY)
    add_footer(s, 17)

    s = new_slide(prs)
    add_title_bar(s, "关键问题 3：时序收敛", "Fitter seed, not the bit15 logic")
    add_kpi_row(s, [("-0.033ns", "SEED 1 (问题)", C_RED),
                    ("+0.062ns", "SEED 3", C_ACCENT),
                    ("+0.321ns", "SEED 5 (最终)", C_GREEN)], top=1.55, height=1.15)
    add_bullets(s, 0.55, 3.05, 12.2, 3.1, [
        "唯一负 slack 路径：SpdRegu Mult36 → KpResult[43]（与 bit15 无关）",
        "原因是 netlist 微调后 fitter 把该临界路径放远，属于布局问题",
        "处理：fitter seed 扫描，SEED 5 将 worst setup 提升到 +0.321ns",
        "最终：TNS=0，所有 corner 均为正；SEED 5 已写入 QSF",
        "注意：后续 RTL/约束变化后需重新检查 STA，不要盲目沿用 seed",
    ], size=14)
    add_text(s, 0.55, 5.95, 12.2, 0.6,
             "结论：这不是功能问题，也不是 bit15 逻辑变慢；是布局器的一次边界结果。",
             13, True, C_ACCENT2)
    add_footer(s, 18)

    s = new_slide(prs)
    add_title_bar(s, "关键问题 4：测速丢帧 / 尖峰", "FIFO read, PHY sampling, request & watchdog")
    add_table(s, 0.55, 1.45, 12.23, 3.6,
              ["问题", "根因", "解决"],
              [
                  ["速度毛刺 / 尖峰", "DeltaData 偶发 0，下一拍补 2 倍", "修正 FIFO 每帧单次读 + 数据保持"],
                  ["PHY error", "100MHz 采样点少，边沿抖动落到判决边缘", "clk_rxtx 提升到 150MHz，Baud 仍 12.5MHz"],
                  ["Strobe / 帧超时", "请求帧过长 / watchdog 过大", "请求 0x09，watchdog 40µs"],
                  ["位置错位", "FIFO 连续 pop，采到旧条目", "写侧 toggle 同步 + rd_pending 门控"],
              ],
              col_widths=[3.0, 5.0, 4.23], body_size=11, header_size=11)
    add_text(s, 0.55, 5.3, 12.2, 1.1,
             "验证：SignalTap 看 o_status[4:1]=0、o_rsp_frame_wr 每 62.5µs 一个、"
             "DeltaData 不出现 0/2 倍交替、SpeedActual≈10000×n。", 12, False, C_ACCENT2)
    add_footer(s, 19)

    # 9 validation
    s = add_section_slide(prs, "05", "验证结果", "Bench validation status")
    add_notes(s, "第五部分：当前验证结果与资源时序。")

    s = new_slide(prs)
    add_title_bar(s, "当前验证结果", "Bench status (Phase 1)")
    add_table(s, 0.55, 1.45, 12.23, 4.4,
              ["验证项", "预期 / 结果", "状态"],
              [
                  ["Raw single-turn 位置", "0 .. 8,388,607（转一圈）", "✅"],
                  ["速度反馈", "100rpm ≈ 1,000,000（0.0001rpm）", "✅"],
                  ["MecAng / ElecAng", "MecAng 0..65535；ElecAng 每圈 P 次", "✅"],
                  ["CRC / 超时故障", "注入后报对应故障", "✅"],
                  ["断电重启", "参数保持，重新初始化正常", "✅"],
                  ["n32EncoderuserFb 范围/零点", "受齿轮/进给/范围/回零偏移影响", "⚠️ 待确认"],
                  ["PHY / Strobe 故障映射", "FPGA o_status 尚未完整映射", "⚠️ 阶段二"],
              ],
              col_widths=[3.4, 6.8, 2.03], body_size=12, header_size=12)
    add_footer(s, 21)
    add_notes(s, "raw 位置与速度已打通；n32EncoderuserFb 的范围/零点问题正在确认配置，"
                 "重点检查电子齿轮、进给常数、位置范围限制、回零/反馈偏移。")

    s = new_slide(prs)
    add_title_bar(s, "资源占用与时序", "Current build (SEED 5)")
    add_kpi_row(s, [("18,925", "LE / 24,624 (77%)", C_ACCENT),
                    ("102 / 132", "DSP 9-bit (77%)", C_ACCENT),
                    ("132,976", "Memory bits (22%)", C_ACCENT),
                    ("0.321ns", "Worst setup slack", C_GREEN)], top=1.5, height=1.15)
    add_table(s, 0.55, 3.0, 7.2, 2.9,
              ["项目", "结果"],
              [
                  ["Worst setup", "+0.321ns @ Slow 125C, clk[0]"],
                  ["TNS", "0.000"],
                  ["所有 corner", "均为正"],
                  ["Fitter seed", "5"],
                  ["关键路径", "PosRegu / EncDeltaCalu（正常）"],
              ],
              col_widths=[2.6, 4.6], body_size=11, header_size=11)
    add_text(s, 8.05, 3.0, 4.7, 0.35, "结论", 16, True, C_PRIMARY)
    add_bullets(s, 8.05, 3.4, 4.7, 2.4, [
        "资源满足 Cyclone 10 LP 10CL025",
        "时序收敛，SEED 5 可复现",
        "后续改 RTL 需重新 STA",
    ], size=13)
    add_footer(s, 22)

    # 10 risks & plan
    s = add_section_slide(prs, "06", "风险与下一步计划", "Known limits and Phase-2 backlog")
    add_notes(s, "最后一部分：当前限制与下一步计划。")

    s = new_slide(prs)
    add_title_bar(s, "当前限制与风险", "Known limitations")
    add_two_col(s, 0.55, 1.45, 12.23, 4.9,
                "功能限制",
                [
                    "PHY / Watchdog / Strobe 未完整映射到 MCU",
                    "EncProtocol 未连接，EncId 恒 0",
                    "多圈、参数读写、EEPROM/ID 未支持",
                    "运行时协议切换未做",
                    "位置模式 PosRef 单位仍需确认",
                ],
                "工程风险",
                [
                    "用户位置范围/零点受齿轮、进给、回零偏移影响",
                    "HEIDENHAIN IP 版权与交付合规",
                    "SEED 5 是布局结果，RTL 改动后需重跑",
                    "现场 PHY 余量需长期验证",
                    "不同编码器分辨率/型号需参数化",
                ], size=13)
    add_footer(s, 24)

    s = new_slide(prs)
    add_title_bar(s, "下一步计划", "Phase 2 and next actions")
    add_table(s, 0.55, 1.45, 12.23, 3.7,
              ["优先级", "事项", "目标"],
              [
                  ["P0", "确认 n32EncoderuserFb 范围/零点", "定位齿轮/进给/范围/回零偏移配置"],
                  ["P1", "PHY / WD / Strobe 故障映射", "MCU 能看到完整 EnDat3 状态"],
                  ["P1", "多圈支持", "ENC_TYPE_ENDAT3_ELEC_MTABS_23_16BIT"],
                  ["P2", "参数读写 / EEPROM / ID", "通过 FPGA request/response"],
                  ["P2", "运行时协议切换", "伺服 OFF、无故障时允许"],
                  ["P2", "Watchdog / 请求码可配", "MCU 寄存器可配"],
              ],
              col_widths=[1.2, 5.4, 5.63], body_size=11, header_size=11)
    add_text(s, 0.55, 5.45, 12.2, 0.9,
             "阶段一目标：单圈 23bit 位置/速度打通；阶段二：多圈、参数、故障完整映射；"
             "阶段三：运行时切换与现场验证。", 13, True, C_ACCENT2)
    add_footer(s, 25)

    # 11 summary
    s = new_slide(prs)
    add_title_bar(s, "总结", "Summary")
    add_bullets(s, 0.55, 1.55, 12.2, 3.6, [
        "EnDat3 协议由 FPGA 实现，MCU 只保留薄适配层",
        "阶段一完成单圈 23bit 位置、速度、机械角/电角度链路",
        "关键问题已闭环：INIT 卡死、bit15 初始化顺序、时序 seed、测速丢帧",
        "资源与时序满足 Cyclone 10 LP 10CL025：LE 77%、DSP 77%、worst setup +0.321ns",
        "当前遗留：用户位置范围/零点确认、PHY/Strobe 故障映射、多圈与参数读写",
    ], size=16)
    add_text(s, 0.55, 5.4, 12.2, 0.8,
             "结论：阶段一目标基本达成，具备进入阶段二（多圈/参数/完整故障）的条件。",
             18, True, C_GREEN)
    add_footer(s, 26)

    # 12 Q&A
    s = new_slide(prs)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SW), Inches(SH))
    bg.fill.solid(); bg.fill.fore_color.rgb = C_PRIMARY; bg.line.fill.background()
    add_text(s, 1.0, 1.8, 11.0, 1.0, "Q & A", 48, True, C_WHITE)
    add_text(s, 1.0, 3.1, 11.0, 0.6, "感谢聆听  |  Thank you", 22, False, RGBColor(0xD6, 0xE6, 0xF5))
    line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.0), Inches(4.0),
                              Inches(2.4), Inches(0.06))
    line.fill.solid(); line.fill.fore_color.rgb = C_ACCENT2; line.line.fill.background()
    add_text(s, 1.0, 4.5, 11.0, 0.4, "附录：关键文件清单", 14, True, RGBColor(0x9F, 0xC5, 0xE8))
    add_bullets(s, 1.0, 4.95, 11.0, 1.8, [
        "FPGA：EncoderTop.v / EncoderSwitch.v / e3_master_basic_top.v / e3_rsp_parser_32.v",
        "FPGA：WriteReg1.v / PmsmCtrlTop_Mars.v / PmsmCtrlTop_Mars.qsf / sdc",
        "MCU：ENC_Endat3.c/h / ENC.c / ENC_Fault.c / ENC_IF.c / ENC_Feedback.c",
        "MCU：CFG_Generic.h / CFG_MotorRating.h / APITable XML / CMake",
    ], size=11, color=RGBColor(0xD6, 0xE6, 0xF5))
    add_notes(s, "Q&A。附录列出关键文件，方便会后查阅。")

    prs.save(path)
    print("saved:", path)


if __name__ == "__main__":
    out_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(out_dir, "EnDat3开发汇报_模板.pptx")
    build(path)
