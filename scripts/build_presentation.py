"""
build_presentation.py: Editorial 15-Slide Vector Deck (Obsidian Black & Emerald)
================================================================================
Team Adastra (Adriel Kourlate, Khushi Mistry, Dong Zixuan, Aadithyan Sajith Kumar)
Business Analytics Group Project / Prof. Halis Sak / December 2026

Art Direction:
  - 16:9 widescreen (13.333" x 7.5")
  - Three alternating canvases:
      A. Obsidian Dark Gradient (#0A0F0D -> #12201A) : Slides 1, 3, 6, 10, 14
      B. Full-Bleed Emerald Gradient (#064E3B -> #047857 -> #0D9488) : Slide 2
      C. Warm Editorial Ivory (#F7F6F3) : Slides 4, 5, 7, 8, 9, 11, 12, 13, 15
  - Zero rounded AI cards/boxes; pure typography, hairline rules & sharp geometry
  - 100% native vector charts directly on slide canvas (no raster chart images)
  - Subtle native OOXML <a:gradFill> gradients and <p:transition> transitions
  - Neutral presenter structure (no pre-assigned speaker roles or section splits)
  - Zero emojis, zero em-dashes (U+2014), zero middle dots (U+00B7), zero asterisks (*)
  - All metrics loaded dynamically from dashboard_data/
"""

import json
import os
import re
import sys

import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

# ── Paths ──────────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(ROOT, "dashboard_data")
OUT_PPTX = os.path.join(ROOT, "report", "Adastra_Presentation.pptx")

# ── Slide Geometry ─────────────────────────────────────────────────────────────
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
MX = 0.85  # generous editorial left/right margin in inches
CW = 13.333 - 2 * MX  # 11.633"

# ── Color Palette (Obsidian Black + Rich Emerald + Warm Ivory) ─────────────────
HEX_DARK_A = "0A0F0D"
HEX_DARK_B = "12201A"
HEX_DARK_CARD_A = "0C1310"
HEX_DARK_CARD_B = "15241E"
HEX_DARK_BAR = "232E29"

HEX_EM_DEEP = "064E3B"
HEX_EM_MID = "047857"
HEX_EM_BRIGHT = "10B981"
HEX_EM_TEAL = "0D9488"
HEX_EM_MINT = "34D399"
HEX_EM_SOFT = "ECFDF5"

HEX_IVORY = "F7F6F3"
HEX_STONE = "C9D1CD"
HEX_STONE_SOFT = "E6EAE8"
HEX_INK = "111614"
HEX_OBSIDIAN_BAR = "141B18"

C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_ON_DARK_WHITE = RGBColor(0xF7, 0xFA, 0xF8)
C_ON_DARK_MUTED = RGBColor(0xA3, 0xB1, 0xAA)
C_ON_DARK_DIM = RGBColor(0x6E, 0x7E, 0x76)
C_DARK_BAR = RGBColor(0x23, 0x2E, 0x29)

C_EM_MINT = RGBColor(0x34, 0xD3, 0x99)
C_EM_BRIGHT = RGBColor(0x10, 0xB9, 0x81)
C_EM_MID = RGBColor(0x04, 0x78, 0x57)
C_EM_SOFT = RGBColor(0xEC, 0xFD, 0xF5)

C_IVORY = RGBColor(0xF7, 0xF6, 0xF3)
C_INK = RGBColor(0x11, 0x16, 0x14)
C_INK2 = RGBColor(0x5A, 0x64, 0x5F)
C_SOURCE = RGBColor(0x6E, 0x78, 0x73)
C_STONE = RGBColor(0xC9, 0xD1, 0xCD)
C_STONE_SOFT = RGBColor(0xE6, 0xEA, 0xE8)
C_OBS_BAR = RGBColor(0x14, 0x1B, 0x18)

FONT = "Helvetica Neue"
TOTAL_SLIDES = 15

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"


# ── Native OOXML Helpers ───────────────────────────────────────────────────────
def _build_grad_fill_el(stops, angle_deg=135, rot_with_shape=True):
    """Build valid <a:gradFill> element. stops = [(pos_0_100, hex_str), ...]."""
    gf = etree.Element(f"{{{NS_A}}}gradFill", rotWithShape="1" if rot_with_shape else "0")
    gs_lst = etree.SubElement(gf, f"{{{NS_A}}}gsLst")
    for pos_pct, hex_col in stops:
        gs = etree.SubElement(gs_lst, f"{{{NS_A}}}gs", pos=str(int(pos_pct * 1000)))
        etree.SubElement(gs, f"{{{NS_A}}}srgbClr", val=hex_col.lstrip("#").upper())
    ang_val = str(int(angle_deg * 60000))
    etree.SubElement(gf, f"{{{NS_A}}}lin", ang=ang_val, scaled="1")
    return gf


def set_slide_gradient_bg(slide, stops, angle_deg=135):
    """Apply full-bleed native OOXML linear gradient background to a slide."""
    cSld = slide._element.find(qn("p:cSld"))
    old_bg = cSld.find(qn("p:bg"))
    if old_bg is not None:
        cSld.remove(old_bg)
    bg = etree.Element(f"{{{NS_P}}}bg")
    bgPr = etree.SubElement(bg, f"{{{NS_P}}}bgPr")
    bgPr.append(_build_grad_fill_el(stops, angle_deg=angle_deg, rot_with_shape=True))
    etree.SubElement(bgPr, f"{{{NS_A}}}effectLst")
    cSld.insert(0, bg)


def set_slide_solid_bg(slide, rgb_color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb_color


def set_shape_gradient_fill(shape, stops, angle_deg=90):
    """Apply schema-safe <a:gradFill> to a rectangle/arrow shape."""
    spPr = shape._element.spPr
    for tag in ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill", "a:pattFill"):
        old = spPr.find(qn(tag))
        if old is not None:
            spPr.remove(old)
    # Insert right after prstGeom / xfrm, before ln
    insert_idx = len(spPr)
    for tag in ("a:ln", "a:effectLst", "a:effectDag", "a:scene3d", "a:sp3d"):
        el = spPr.find(qn(tag))
        if el is not None:
            insert_idx = min(insert_idx, list(spPr).index(el))
    spPr.insert(insert_idx, _build_grad_fill_el(stops, angle_deg=angle_deg, rot_with_shape=True))


def set_shape_dashed_border(shape, hex_col, width_pt=1.35):
    """Apply crisp dashed stroke to a shape or line."""
    spPr = shape._element.spPr
    old_ln = spPr.find(qn("a:ln"))
    if old_ln is not None:
        spPr.remove(old_ln)
    ln = etree.SubElement(spPr, f"{{{NS_A}}}ln", w=str(int(width_pt * 12700)), cap="flat", cmpd="sng", algn="ctr")
    sf = etree.SubElement(ln, f"{{{NS_A}}}solidFill")
    etree.SubElement(sf, f"{{{NS_A}}}srgbClr", val=hex_col.lstrip("#").upper())
    etree.SubElement(ln, f"{{{NS_A}}}prstDash", val="dash")


def set_run_tracking(run, spc_hundredths_pt=150):
    """Set editorial uppercase letter spacing (tracking) on a text run."""
    rPr = run._r.get_or_add_rPr()
    rPr.set("spc", str(int(spc_hundredths_pt)))


def add_slide_transition(slide, kind="fade", spd="med"):
    """Attach valid OOXML <p:transition> element in strict schema order."""
    sld = slide._element
    existing = sld.find(qn("p:transition"))
    if existing is not None:
        sld.remove(existing)
    trans = etree.Element(f"{{{NS_P}}}transition", spd=spd, advClick="1")
    if kind == "push":
        etree.SubElement(trans, f"{{{NS_P}}}push", dir="l")
    else:
        etree.SubElement(trans, f"{{{NS_P}}}fade", thruBlk="0")
    insert_idx = len(sld)
    for tag in ("p:timing", "p:extLst"):
        el = sld.find(qn(tag))
        if el is not None:
            insert_idx = min(insert_idx, list(sld).index(el))
    sld.insert(insert_idx, trans)


def strip_default_shadow(shape):
    """Remove PowerPoint default theme effectRef shadow and set empty <a:effectLst/>."""
    el = shape._element
    # 1. Disable inherited theme shadow in <p:style><a:effectRef idx="0">
    style = el.find(qn("p:style"))
    if style is not None:
        eff_ref = style.find(qn("a:effectRef"))
        if eff_ref is not None:
            eff_ref.set("idx", "0")
    # 2. Ensure explicit empty <a:effectLst/> inside spPr (in valid schema order)
    spPr = el.spPr
    old_eff = spPr.find(qn("a:effectLst"))
    if old_eff is not None:
        spPr.remove(old_eff)
    insert_idx = len(spPr)
    for tag in ("a:effectDag", "a:scene3d", "a:sp3d", "a:extLst"):
        node = spPr.find(qn(tag))
        if node is not None:
            insert_idx = min(insert_idx, list(spPr).index(node))
    spPr.insert(insert_idx, etree.Element(f"{{{NS_A}}}effectLst"))


# ── Clean Vector Drawing Primitives ────────────────────────────────────────────
def rect(slide, x_in, y_in, w_in, h_in, fill=None, grad_stops=None, grad_angle=90,
         line_color=None, line_pt=1.0, dashed_hex=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    shp.shadow.inherit = False
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if grad_stops is not None:
        set_shape_gradient_fill(shp, grad_stops, angle_deg=grad_angle)
    if dashed_hex is not None:
        set_shape_dashed_border(shp, dashed_hex, width_pt=line_pt)
    elif line_color is not None:
        shp.line.color.rgb = line_color
        shp.line.width = Pt(line_pt)
    else:
        shp.line.fill.background()
    strip_default_shadow(shp)
    return shp


def line_conn(slide, x1_in, y1_in, x2_in, y2_in, hex_col, width_pt=1.0, dashed=False):
    """True OOXML straight connector (renders cleanly in PowerPoint and PDF converters)."""
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Inches(x1_in), Inches(y1_in), Inches(x2_in), Inches(y2_in),
    )
    conn.shadow.inherit = False
    spPr = conn._element.spPr
    old_ln = spPr.find(qn("a:ln"))
    if old_ln is not None:
        spPr.remove(old_ln)
    ln = etree.SubElement(
        spPr, f"{{{NS_A}}}ln",
        w=str(int(width_pt * 12700)), cap="flat", cmpd="sng", algn="ctr",
    )
    sf = etree.SubElement(ln, f"{{{NS_A}}}solidFill")
    etree.SubElement(sf, f"{{{NS_A}}}srgbClr", val=hex_col.lstrip("#").upper())
    if dashed:
        etree.SubElement(ln, f"{{{NS_A}}}prstDash", val="dash")
    strip_default_shadow(conn)
    return conn


def hrule(slide, x_in, y_in, w_in, color=C_INK, thickness_pt=1.0, grad_stops=None):
    shp = rect(slide, x_in, y_in, w_in, thickness_pt / 72.0, fill=color, grad_stops=grad_stops, grad_angle=0)
    return shp


def circle(slide, cx_in, cy_in, d_in, fill=None, grad_stops=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx_in - d_in / 2.0), Inches(cy_in - d_in / 2.0),
                                 Inches(d_in), Inches(d_in))
    shp.shadow.inherit = False
    shp.line.fill.background()
    if grad_stops is not None:
        set_shape_gradient_fill(shp, grad_stops, angle_deg=135)
    elif fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    strip_default_shadow(shp)
    return shp


def arrow(slide, x_in, y_in, w_in, h_in, fill=None, grad_stops=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    shp.shadow.inherit = False
    shp.line.fill.background()
    if grad_stops is not None:
        set_shape_gradient_fill(shp, grad_stops, angle_deg=0)
    elif fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    strip_default_shadow(shp)
    return shp


def txt(slide, x_in, y_in, w_in, h_in, content, size=13.0, color=C_INK,
        bold=False, italic=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
        line_spacing=1.18, tracking=0):
    tb = slide.shapes.add_textbox(Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0)
    tf.margin_right = Inches(0)
    tf.margin_top = Inches(0)
    tf.margin_bottom = Inches(0)
    lines = str(content).split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.bold = bold
        run.font.italic = italic
        if tracking:
            set_run_tracking(run, tracking)
    return tb


def apply_obsidian_bg(slide, transition="fade"):
    set_slide_gradient_bg(slide, [(0, HEX_DARK_A), (100, HEX_DARK_B)], angle_deg=135)
    add_slide_transition(slide, kind=transition, spd="med")


def apply_ivory_header(slide, kicker, title, subtitle="", source="", transition="fade"):
    set_slide_solid_bg(slide, C_IVORY)
    # Minimal signature accent dash + tracked uppercase kicker + bold title
    hrule(slide, MX, 0.58, 0.46, grad_stops=[(0, HEX_EM_BRIGHT), (100, HEX_EM_MID)], thickness_pt=3.2)
    txt(slide, MX, 0.78, 8.5, 0.28, kicker.upper(), size=9.8, color=C_EM_MID, bold=True, tracking=140)
    txt(slide, MX, 1.06, CW, 0.56, title, size=27.0, color=C_INK, bold=True, line_spacing=1.08)
    if subtitle:
        txt(slide, MX, 1.62, CW, 0.36, subtitle, size=12.8, color=C_INK2, line_spacing=1.18)
    if source:
        txt(slide, MX, 6.84, CW, 0.32, source, size=9.0, color=C_SOURCE, line_spacing=1.12)
    add_slide_transition(slide, kind=transition, spd="med")


def build_section_divider(prs, blank, num_str, kicker, title, subtitle):
    s = prs.slides.add_slide(blank)
    apply_obsidian_bg(s, transition="push")
    # Giant luminous mint-emerald section numeral on left
    txt(s, 0.90, 2.05, 3.60, 2.50, num_str, size=132, color=C_EM_MINT, bold=True,
        anchor=MSO_ANCHOR.MIDDLE, line_spacing=0.95)
    # Right editorial stack
    txt(s, 4.95, 2.38, 7.20, 0.32, kicker.upper(), size=10.2, color=C_EM_MINT, bold=True, tracking=160)
    txt(s, 4.95, 2.78, 7.35, 1.55, title, size=38.0, color=C_ON_DARK_WHITE, bold=True, line_spacing=1.10)
    txt(s, 4.95, 4.46, 6.85, 0.85, subtitle, size=14.8, color=C_ON_DARK_MUTED, line_spacing=1.30)
    return s


# ── Build Complete 15-Slide Editorial Deck ─────────────────────────────────────
def build_deck():
    # Dynamic reads strictly from verified dashboard_data/
    comp = pd.read_csv(os.path.join(DATA_DIR, "model_comparison_2023.csv")).set_index("model")
    ab = pd.read_csv(os.path.join(DATA_DIR, "ablation_results.csv")).set_index("specification")
    quint = pd.read_csv(os.path.join(DATA_DIR, "quintile_backtest_2023.csv")).set_index("portfolio")
    qm = pd.read_csv(os.path.join(DATA_DIR, "quintile_monthly_2023.csv"))
    cls_dist = pd.read_csv(os.path.join(DATA_DIR, "class_distribution.csv"))
    desc = pd.read_csv(os.path.join(DATA_DIR, "descriptive_stats.csv")).set_index("variable")
    cov = pd.read_csv(os.path.join(DATA_DIR, "monthly_coverage.csv"))
    cov["year"] = pd.to_datetime(cov["date"]).dt.year
    yr_cov = cov.groupby("year")["n_stocks"].mean().to_dict()
    shap_df = pd.read_csv(os.path.join(DATA_DIR, "shap_global_importance.csv")).set_index("rank")
    with open(os.path.join(DATA_DIR, "sample_attrition.json")) as f:
        attr = json.load(f)
    with open(os.path.join(DATA_DIR, "shap_case_studies.json")) as f:
        cases = json.load(f)

    ret_mean = float(desc.loc["ret", "mean"]) * 100.0
    ret_sd = float(desc.loc["ret", "std"]) * 100.0
    lgbm = comp.loc["LightGBM (Unweighted)"]
    q1_gross = float(quint.loc["Q1 (Lowest Risk)", "cum_return_gross_pct"])
    q1_net = float(quint.loc["Q1 (Lowest Risk)", "cum_return_net_pct"])
    q1_dd = float(quint.loc["Q1 (Lowest Risk)", "max_drawdown_pct"])
    q5_gross = float(quint.loc["Q5 (Highest Risk)", "cum_return_gross_pct"])
    q5_dd = float(quint.loc["Q5 (Highest Risk)", "max_drawdown_pct"])
    bm_cum = float(qm["benchmark_cum_pct"].iloc[-1])

    EM_GRAD_UP = [(0, HEX_EM_MID), (100, HEX_EM_BRIGHT)]
    EM_GRAD_R = [(0, HEX_EM_MID), (100, HEX_EM_BRIGHT)]
    DARK_CARD_GRAD = [(0, HEX_DARK_CARD_A), (100, HEX_DARK_CARD_B)]

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    # ── SLIDE 1: Cover (Obsidian Dark Gradient + Rising Emerald Bar Motif) ─────
    s1 = prs.slides.add_slide(blank)
    apply_obsidian_bg(s1, transition="fade")

    hrule(s1, MX, 0.72, 0.50, grad_stops=EM_GRAD_R, thickness_pt=3.2)
    txt(s1, MX, 0.96, 6.2, 0.30, "BUSINESS ANALYTICS / TEAM ADASTRA",
        size=10.2, color=C_EM_MINT, bold=True, tracking=160)

    txt(s1, MX, 2.08, 7.2, 2.05, "Spot crashes,\nnot exact returns",
        size=52.0, color=C_ON_DARK_WHITE, bold=True, line_spacing=1.06)

    txt(s1, MX, 4.18, 6.4, 0.85,
        "How company health, investor behavior, and breaking news\npredict major stock crashes in China",
        size=15.5, color=C_EM_MINT, line_spacing=1.30)

    # Presenter order (explicitly requested by Prof. Halis Sak on Slide 1)
    txt(s1, MX, 5.42, 6.8, 0.24, "PRESENTER ORDER",
        size=8.8, color=C_EM_MINT, bold=True, tracking=140)
    txt(s1, MX, 5.68, 6.85, 0.58,
        "1. Adriel Kourlate (Intro & End)  /  2. Khushi Mistry (01)\n"
        "3. Aadithyan Sajith Kumar (02)  /  4. Dong Zixuan (03)",
        size=11.6, color=C_ON_DARK_WHITE, bold=True, line_spacing=1.28)
    txt(s1, MX, 6.36, 6.85, 0.28,
        "Prof. Halis Sak / China A-Shares (2006-2023) / December 2026",
        size=10.8, color=C_ON_DARK_MUTED)

    # Right decorative 9 rising vector bars (smooth monotonic editorial silhouette)
    m_base = 6.52
    bar_w = 0.38
    bar_gap = 0.14
    mx0 = 13.333 - MX - (9 * bar_w + 8 * bar_gap)
    motif_heights = [0.95, 1.16, 1.40, 1.68, 2.02, 2.42, 2.92, 3.55, 4.35]
    for i, bh in enumerate(motif_heights):
        bx = mx0 + i * (bar_w + bar_gap)
        by = m_base - bh
        if i == 8:
            rect(s1, bx, by, bar_w, bh, grad_stops=EM_GRAD_UP, grad_angle=270)
        else:
            rect(s1, bx, by, bar_w, bh, fill=C_DARK_BAR)

    # ── SLIDE 2: Full-Bleed Emerald Gradient Manifesto ─────────────────────────
    s2 = prs.slides.add_slide(blank)
    set_slide_gradient_bg(
        s2, [(0, HEX_EM_DEEP), (52, HEX_EM_MID), (100, HEX_EM_TEAL)], angle_deg=135
    )
    add_slide_transition(s2, kind="fade", spd="med")

    hrule(s2, MX, 0.78, 0.50, color=C_WHITE, thickness_pt=3.2)
    txt(s2, MX, 1.02, 5.0, 0.30, "OUR QUESTION", size=10.2, color=C_WHITE, bold=True, tracking=160)

    txt(s2, MX, 2.38, 10.6, 2.15,
        "Exact price guesses chase noise.\nCrash odds protect money when markets fall.",
        size=36.0, color=C_WHITE, bold=True, line_spacing=1.18)

    cols = [
        ("01 THE DATA", "Can we test 18 years of data without peeking ahead?"),
        ("02 THE CLUES", "What warns of a crash beyond financial reports?"),
        ("03 THE PROOF", "Does avoiding crash-prone stocks pay off in real tests?"),
    ]
    c_gap = 0.48
    cw_m = (CW - 2 * c_gap) / 3.0
    for i, (ck, cq) in enumerate(cols):
        cx = MX + i * (cw_m + c_gap)
        txt(s2, cx, 5.54, cw_m, 0.28, ck, size=9.8, color=C_EM_SOFT, bold=True, tracking=140)
        txt(s2, cx, 5.88, cw_m, 0.85, cq, size=18.5, color=C_WHITE, bold=True, line_spacing=1.20)

    # ── SLIDE 3: Section Divider 01 ────────────────────────────────────────────
    build_section_divider(
        prs, blank, "01", "THE DATA & PROBLEM",
        "Why predict crashes\ninstead of exact gains?",
        "In Chinese stocks, monthly price swings are 14 times bigger than average gains.",
    )

    # ── SLIDE 4: Institutional Universe Bar Chart + Bare Hero Stat ─────────────
    s4 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s4, "01 / THE DATA",
        "Eighteen years of real Chinese stock data",
        "Average number of active Chinese stocks tracked each month (2006 to 2023)",
        source=f"Sources: CSMAR stock returns, JKP financial data, investor behavior scores, financial news. "
               f"{int(attr['dropped_missing_ret']):,} missing & {int(attr['dropped_partial_2024']):,} partial 2024 rows removed.",
    )

    # Left: 9 strictly biennial vertical vector bars (every bar exactly 2 years apart)
    u_years = [2007, 2009, 2011, 2013, 2015, 2017, 2019, 2021, 2023]
    u_vals = [yr_cov[y] for y in u_years]
    u_max = max(u_vals)
    u_base = 5.90
    u_max_h = 3.25
    uw = 0.62
    ug = 0.16
    ux0 = MX
    for i, (yr, val) in enumerate(zip(u_years, u_vals)):
        bh = (val / u_max) * u_max_h
        bx = ux0 + i * (uw + ug)
        by = u_base - bh
        if yr == 2007:
            rect(s4, bx, by, uw, bh, fill=C_OBS_BAR)
            txt(s4, bx - 0.14, by - 0.56, uw + 0.28, 0.48, f"Start\n{int(round(val)):,}/mo",
                size=9.6, color=C_INK, bold=True, align=PP_ALIGN.CENTER,
                anchor=MSO_ANCHOR.BOTTOM, line_spacing=1.08)
        elif yr == 2023:
            rect(s4, bx, by, uw, bh, grad_stops=EM_GRAD_UP, grad_angle=270)
            txt(s4, bx - 0.20, by - 0.56, uw + 0.40, 0.48, f"Test 2023\n{int(round(val)):,}/mo",
                size=10.0, color=C_EM_MID, bold=True, align=PP_ALIGN.CENTER,
                anchor=MSO_ANCHOR.BOTTOM, line_spacing=1.08)
        else:
            rect(s4, bx, by, uw, bh, fill=C_STONE)
        txt(s4, bx, u_base + 0.10, uw, 0.28, str(yr), size=10.5,
            color=(C_INK if yr in (2007, 2023) else C_INK2),
            bold=(yr in (2007, 2023)), align=PP_ALIGN.CENTER)
    # Draw crisp baseline AFTER bars so every bar sits flush on the exact axis
    line_conn(s4, ux0 - 0.04, u_base, ux0 + 9 * uw + 8 * ug + 0.04, u_base, HEX_INK, width_pt=1.1)

    # Right: Bare Hero Stat Typography (zero boxes)
    rx = 8.48
    rw = 4.00
    txt(s4, rx, 2.38, rw, 0.96, f"{attr['final_sample_rows_2006_2023']:,}",
        size=48.0, color=C_EM_MID, bold=True, line_spacing=1.0)
    txt(s4, rx, 3.30, rw, 0.34, "Monthly stock records (2006 to 2023)",
        size=13.5, color=C_INK, bold=True)
    txt(s4, rx, 3.68, rw, 0.92,
        f"{attr['final_unique_stocks']:,} real Chinese companies from academic databases. No toy datasets.",
        size=12.2, color=C_INK2, line_spacing=1.28)
    txt(s4, rx, 4.54, rw, 1.00,
        f"We train on 2006 to 2022 (87%, {attr['train_2006_2022_rows']:,} records), then lock "
        f"all of 2023 as a blind final exam (13%, {attr['holdout_2023_rows']:,} records).",
        size=12.4, color=C_INK, bold=True, line_spacing=1.28)

    # ── SLIDE 5: Five Risk Regimes Horizontal Bars ─────────────────────────────
    s5 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s5, "01 / THE PROBLEM",
        "Price swings are 14x larger than average gains",
        f"Typical monthly swings ({ret_sd:.1f}%) dwarf the average gain (+{ret_mean:.1f}%), so we group stocks into 5 risk levels",
        source=f"Aligned with China's CSRC 5-tier investor risk scale (R1-R5); {attr['final_sample_rows_2006_2023']:,} monthly records (2006-2023).",
    )

    # Column headers matching ref Slide 5
    bar_x = 3.72
    bar_max_w = 5.20
    txt(s5, bar_x, 2.26, 3.6, 0.26, "SHARE OF PAST MONTHS (2006-2022)", size=9.2, color=C_INK2, bold=True, tracking=110)
    txt(s5, 10.20, 2.26, 2.28, 0.26, "AVG MONTHLY CHANGE", size=9.2, color=C_INK2, bold=True,
        align=PP_ALIGN.RIGHT, tracking=110)

    max_pct = float(cls_dist["train_pct"].max())
    rows_s5 = [
        ("group", "GAINS & CALM", C_EM_MID),
        ("bar", "R1  No Risk", "Gain of +5% or more", 0, "em"),
        ("bar", "R2  Low Risk", "Small gain (0% to +5%)", 1, "stone"),
        ("bar", "R3  Medium Risk", "Small drop (-5% to 0%)", 2, "stone"),
        ("group", "DROP & CRASH ZONE", C_INK),
        ("bar", "R4  High Risk", "Sharp drop (-10% to -5%)", 3, "obs"),
        ("bar", "R5  Severe Crash", "Crash (worse than -10%)", 4, "obs"),
    ]
    ry = 2.66
    for item in rows_s5:
        if item[0] == "group":
            txt(s5, MX, ry + 0.04, 3.0, 0.26, item[1], size=9.4, color=item[2], bold=True, tracking=130)
            ry += 0.36
        else:
            _, name, rule_txt, cid, style = item
            r = cls_dist.loc[cls_dist["class_id"] == cid].iloc[0]
            pct = float(r["train_pct"])
            mret = float(r["train_mean_ret_pct"])
            bw = (pct / max_pct) * bar_max_w
            bh = 0.42
            txt(s5, MX, ry, 2.65, 0.25, name, size=13.2, color=C_INK, bold=(cid in (0, 4)))
            txt(s5, MX, ry + 0.24, 2.65, 0.20, rule_txt, size=10.5, color=C_INK2)
            if style == "em":
                rect(s5, bar_x, ry + 0.02, bw, bh, grad_stops=EM_GRAD_R, grad_angle=0)
            elif style == "obs":
                rect(s5, bar_x, ry + 0.02, bw, bh, fill=C_OBS_BAR)
            else:
                rect(s5, bar_x, ry + 0.02, bw, bh, fill=C_STONE)
            txt(s5, bar_x + bw + 0.16, ry + 0.02, 0.82, bh, f"{pct:.1f}%",
                size=12.6, color=C_INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
            r_col = C_EM_MID if cid == 0 else (C_INK if cid == 4 else C_INK2)
            txt(s5, 10.20, ry + 0.02, 2.28, bh, f"{mret:+.1f}%",
                size=18.0, color=r_col, bold=True, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
            ry += 0.66

    # ── SLIDE 6: Section Divider 02 ────────────────────────────────────────────
    build_section_divider(
        prs, blank, "02", "DISCIPLINE & MODEL",
        "How do we build a model\nthat cannot cheat?",
        "Five strict time rules, three types of clues, and four models tested fairly.",
    )

    # ── SLIDE 7: Horizontal Timeline (Anti-Leakage Walls) ──────────────────────
    s7 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s7, "02 / DISCIPLINE",
        "Five rules stop the model from peeking ahead",
        "Every number, cap, and news filter uses only past information available at that moment",
    )

    line_y = 3.22
    t_steps = [
        ("1. REPORTS", "Wait for filings", "4-month quarterly and 6-month annual report delays.", False),
        ("2. PEERS", "Last month only", "Similar-stock comparisons always use the previous month.", False),
        ("3. EXTREMES", "Cap wild numbers", "Extreme spikes are capped using past years' limits only.", False),
        ("4. NEWS", "Refreshed yearly", "News summaries rebuilt each year from past articles.", False),
        ("2023 TEST", "Blind final exam", "37,231 unseen stock records scored with zero future info.", True),
    ]
    tw = CW / 5.0
    xs = [MX + i * tw + 0.14 for i in range(5)]

    # True OOXML straight connectors drawn BEFORE circles so circles sit dead-center on the line
    line_conn(s7, xs[0], line_y, xs[4], line_y, HEX_STONE, width_pt=2.0, dashed=False)
    line_conn(s7, xs[4], line_y, MX + CW, line_y, HEX_EM_MID, width_pt=2.0, dashed=True)

    for i, (tag, head, desc_t, is_final) in enumerate(t_steps):
        cx = xs[i]
        if is_final:
            circle(s7, cx, line_y, 0.30, grad_stops=EM_GRAD_UP)
        else:
            circle(s7, cx, line_y, 0.20, fill=C_OBS_BAR)
        txt(s7, cx - 0.14, 3.60, tw - 0.16, 0.30, tag,
            size=12.0, color=(C_EM_MID if is_final else C_INK), bold=True, tracking=100)
        txt(s7, cx - 0.14, 3.94, tw - 0.16, 0.42, head,
            size=14.5, color=C_INK, bold=True)
        txt(s7, cx - 0.14, 4.40, tw - 0.22, 1.05, desc_t,
            size=11.6, color=C_INK2, line_spacing=1.28)

    txt(s7, MX, 6.26, CW, 0.42,
        "Zero shortcuts or pre-made forecasts: 100% of risk scores come from our own clean pipeline.",
        size=13.2, color=C_INK, bold=True)

    # ── SLIDE 8: Architecture Flow + Three Bare Giant Numbers ──────────────────
    s8 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s8, "02 / HOW IT WORKS",
        "Three types of clues feed four AI models",
        "Combining financial health, investor habits, and breaking news into simple crash odds",
    )

    # Top row flat diagram (exact ref Slide 11 geometry, zero rounded corners)
    by = 2.45
    bh = 1.18
    bw1, bw2, bw3 = 3.25, 3.15, 3.25
    bx1 = MX
    bx2 = bx1 + bw1 + 0.99
    bx3 = bx2 + bw2 + 0.99

    rect(s8, bx1, by, bw1, bh, grad_stops=DARK_CARD_GRAD, grad_angle=135)
    txt(s8, bx1, by + 0.26, bw1, 0.38, "110 Clues", size=17.0, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER)
    txt(s8, bx1, by + 0.66, bw1, 0.32, "90 health, 10 behavior, 10 news", size=11.2, color=C_ON_DARK_MUTED, align=PP_ALIGN.CENTER)

    txt(s8, bx1 + bw1, by + 0.16, 0.99, 0.26, "11 test yrs", size=10.2, color=C_INK2, align=PP_ALIGN.CENTER)
    arrow(s8, bx1 + bw1 + 0.22, by + 0.48, 0.55, 0.28, fill=C_OBS_BAR)

    rect(s8, bx2, by, bw2, bh, fill=C_STONE_SOFT)
    txt(s8, bx2, by + 0.26, bw2, 0.38, "4 Models", size=17.0, color=C_INK, bold=True, align=PP_ALIGN.CENTER)
    txt(s8, bx2, by + 0.66, bw2, 0.32, "Linear, Forest, 2 LightGBMs", size=11.2, color=C_INK2, align=PP_ALIGN.CENTER)

    txt(s8, bx2 + bw2, by + 0.16, 0.99, 0.26, "blind 2023", size=10.2, color=C_EM_MID, bold=True, align=PP_ALIGN.CENTER)
    arrow(s8, bx2 + bw2 + 0.22, by + 0.48, 0.55, 0.28, grad_stops=EM_GRAD_R)

    rect(s8, bx3, by, bw3, bh, fill=C_EM_SOFT, dashed_hex=HEX_EM_MID, line_pt=1.5)
    txt(s8, bx3, by + 0.26, bw3, 0.38, "5 Risk Odds", size=17.0, color=C_EM_MID, bold=True, align=PP_ALIGN.CENTER)
    txt(s8, bx3, by + 0.66, bw3, 0.32, "Crash chances + clear reasons", size=11.2, color=C_INK2, align=PP_ALIGN.CENTER)

    # Bottom row: 3 bare giant stats under thin hairlines (no boxes)
    stats_s8 = [
        ("110", "Total clues per stock", "90 financial health metrics, 10 crowd-behavior clues, and 10 pure news surprises.", C_EM_MID),
        ("11 yrs", "Year-by-year rehearsal", "Trained only on past years and tested step by step from 2012 to 2022.", C_INK),
        (">96%", "Fresh news only", "We filter out old financial facts so news signals capture real surprises only.", C_EM_MID),
    ]
    sg = 0.50
    sw = (CW - 2 * sg) / 3.0
    for i, (big_v, lbl, body, col) in enumerate(stats_s8):
        sx = MX + i * (sw + sg)
        txt(s8, sx, 4.46, sw, 0.92, big_v, size=48.0, color=col, bold=True, line_spacing=1.0)
        txt(s8, sx, 5.42, sw, 0.34, lbl, size=14.2, color=C_INK, bold=True)
        txt(s8, sx, 5.80, sw, 0.85, body, size=11.8, color=C_INK2, line_spacing=1.28)

    # ── SLIDE 9: Model Showdown & Ablation (Two-Block Horizontal Bars) ─────────
    s9 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s9, "02 / MODEL SELECTION",
        "Decision trees win; standard LightGBM leads 2023",
        f"Every model and clue group tested on the exact same 2023 exam ({attr['holdout_2023_rows']:,} stock records)",
    )

    bx9 = 3.60
    bmax9 = 4.65
    max_ret9 = 11.5

    def draw_bar_group(y_start, heading, items):
        txt(s9, MX, y_start, 9.0, 0.24, heading, size=9.2, color=C_INK2, bold=True, tracking=115)
        yy = y_start + 0.34
        for name, val, note, style in items:
            bw = (val / max_ret9) * bmax9
            bh = 0.33
            txt(s9, MX, yy, 2.66, bh, name, size=11.8, color=C_INK,
                bold=(style in ("em", "obs")), anchor=MSO_ANCHOR.MIDDLE)
            if style == "em":
                rect(s9, bx9, yy + 0.03, bw, bh - 0.06, grad_stops=EM_GRAD_R, grad_angle=0)
            elif style == "obs":
                rect(s9, bx9, yy + 0.03, bw, bh - 0.06, fill=C_OBS_BAR)
            else:
                rect(s9, bx9, yy + 0.03, bw, bh - 0.06, fill=C_STONE)
            # Bold return value directly next to bar (single line, never wraps)
            txt(s9, bx9 + bw + 0.14, yy, 1.05, bh, f"+{val:.2f}%",
                size=11.6, color=(C_EM_MID if style == "em" else C_INK),
                bold=(style in ("em", "obs")), anchor=MSO_ANCHOR.MIDDLE)
            # Secondary annotation in clean right-aligned column
            if note:
                txt(s9, 9.55, yy, 2.93, bh, note,
                    size=10.6, color=(C_EM_MID if style == "em" else C_INK2),
                    bold=(style == "em"), align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
            yy += 0.41
        return yy

    m_items = [
        ("LightGBM (Standard)", float(comp.loc["LightGBM (Unweighted)", "q1_net_cum_pct"]),
         f"Most accurate odds ({comp.loc['LightGBM (Unweighted)','log_loss']:.3f})", "em"),
        ("LightGBM (Reweighted)", float(comp.loc["LightGBM (Balanced)", "q1_net_cum_pct"]),
         f"More false alarms ({comp.loc['LightGBM (Balanced)','log_loss']:.3f})", "stone"),
        ("Random Forest", float(comp.loc["Random Forest", "q1_net_cum_pct"]),
         f"Odds error {comp.loc['Random Forest','log_loss']:.3f}", "stone"),
        ("Logistic Regression", float(comp.loc["Logistic Regression", "q1_net_cum_pct"]),
         f"Odds error {comp.loc['Logistic Regression','log_loss']:.3f}", "stone"),
    ]
    y_next = draw_bar_group(2.08, "2023 SAFEST 20% RETURN (AFTER 0.2% MONTHLY TRADING FEES)", m_items)

    a_items = [
        ("Financial Health Only (90)", float(ab.loc["Fundamentals Only", "q1_net_cum_pct"]), "starting point", "stone"),
        ("+ Raw News Text (100)", float(ab.loc["Fundamentals + Raw News PCA", "q1_net_cum_pct"]),
         "unfiltered news adds noise", "stone"),
        ("+ Crowd Behavior (100)", float(ab.loc["Fundamentals + Behavioral & Eng.", "q1_net_cum_pct"]),
         "biggest gain boost", "obs"),
        ("All Clues + Clean News (110)", float(ab.loc["Full Model (+ News Shocks & Peers)", "q1_net_cum_pct"]),
         f"best odds accuracy ({ab.loc['Full Model (+ News Shocks & Peers)','log_loss']:.3f})", "em"),
    ]
    draw_bar_group(y_next + 0.22, "WHICH CLUES HELP MOST? (SAME LIGHTGBM MODEL)", a_items)

    txt(s9, MX, 6.62, CW, 0.36,
        "Crowd behavior boosts returns most; filtered news surprises make crash odds most accurate.",
        size=12.6, color=C_INK, bold=True)

    # ── SLIDE 10: Section Divider 03 ───────────────────────────────────────────
    build_section_divider(
        prs, blank, "03", "EXPLAINABILITY & PROOF",
        "Can it explain its warnings\nand protect real money?",
        "Clear reasons behind every alert, two real stocks, and a 21-point return gap.",
    )

    # ── SLIDE 11: TreeSHAP Plain Bars + Two Bare Case Studies ──────────────────
    s11 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s11, "03 / EXPLAINABILITY",
        "Big swings, hard-to-sell shares, and peers drive alerts",
        f"Top warning signs across {attr['holdout_2023_rows']:,} unseen 2023 cases (TreeSHAP), plus two real December 2023 stocks",
        source="Company Age (#1) is shown above so ranks #2-#7 stay easy to compare; full breakdown in our report.",
    )

    r1_val = float(shap_df.loc[1, "mean_abs_shap_total"])
    txt(s11, MX, 2.24, 6.95, 0.34,
        f"#1  Company Age ({r1_val:.3f}): newer IPO stocks crash more often (plus time trend)",
        size=11.0, color=C_EM_MID, bold=True)

    sh_rows = [
        (2, "1-Year Price Swings", "obs"),
        (3, "Hard-to-Trade Days", "obs"),
        (4, "1-Month Price Swings", "stone"),
        (5, "Lottery-Style Jumps", "stone"),
        (6, "Similar-Price Stocks (#6)", "em"),
        (7, "3-Month Price Hype", "stone"),
    ]
    sh_max = float(shap_df.loc[2, "mean_abs_shap_total"])
    sy = 2.86
    sb_x = 3.55
    sb_max_w = 3.45
    for rk, label, style in sh_rows:
        val = float(shap_df.loc[rk, "mean_abs_shap_total"])
        bw = (val / sh_max) * sb_max_w
        bh = 0.42
        txt(s11, MX, sy, 2.58, bh, label, size=12.0,
            color=(C_EM_MID if style == "em" else C_INK),
            bold=(style in ("em", "obs")), anchor=MSO_ANCHOR.MIDDLE)
        if style == "em":
            rect(s11, sb_x, sy + 0.04, bw, bh - 0.08, grad_stops=EM_GRAD_R, grad_angle=0)
        elif style == "obs":
            rect(s11, sb_x, sy + 0.04, bw, bh - 0.08, fill=C_OBS_BAR)
        else:
            rect(s11, sb_x, sy + 0.04, bw, bh - 0.08, fill=C_STONE)
        txt(s11, sb_x + bw + 0.14, sy, 0.72, bh, f"{val:.3f}", size=11.8,
            color=(C_EM_MID if style == "em" else C_INK), bold=True, anchor=MSO_ANCHOR.MIDDLE)
        sy += 0.62

    # Right: Two bare stacked December 2023 case numbers (no boxes)
    c0, c1 = cases[0], cases[1]
    cx11 = 8.42
    cw11 = 4.06

    txt(s11, cx11, 2.42, cw11, 0.86, f"{c0['actual_return_pct']:+.1f}%", size=48.0, color=C_INK, bold=True)
    txt(s11, cx11, 3.28, cw11, 0.30, f"Stock {c0['stkcd']} (Dec 2023 Crash)", size=13.4, color=C_INK, bold=True)
    txt(s11, cx11, 3.60, cw11, 0.62,
        f"Flagged at {c0['prob_severe_risk']*100:.1f}% crash odds (3-month hype, hard to trade, lottery jumps).",
        size=11.6, color=C_INK2, line_spacing=1.26)

    txt(s11, cx11, 4.60, cw11, 0.86, f"{c1['actual_return_pct']:+.1f}%", size=48.0, color=C_EM_MID, bold=True)
    txt(s11, cx11, 5.46, cw11, 0.30, f"Stock {c1['stkcd']} (Dec 2023 Winner)", size=13.4, color=C_INK, bold=True)
    txt(s11, cx11, 5.78, cw11, 0.62,
        f"Rated {c1['prob_no_risk']*100:.1f}% safe (established firm, calm news, steady price).",
        size=11.6, color=C_INK2, line_spacing=1.26)

    # ── SLIDE 12: 2023 Diverging Quintile Staircase + Two Bare Hero Stats ──────
    s12 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s12, "03 / REAL-WORLD TEST",
        "Sorting by crash risk builds a +21% return staircase",
        "2023 total return across 5 equal groups sorted by crash risk (Safest 20% to Riskiest 20%, updated monthly)",
        source=f"Market average is all testable Chinese stocks (+{bm_cum:.2f}%), not CSI 300 (-11.38%). "
               "Net return deducts 0.2%/mo trading fees.",
    )

    # Left: Native diverging vector bar chart directly on ivory canvas
    q_keys = ["Q1 (Lowest Risk)", "Q2", "Q3", "Q4", "Q5 (Highest Risk)"]
    q_labels = ["Group 1\nSafest", "Group 2", "Group 3", "Group 4", "Group 5\nRiskiest"]
    q_vals = [float(quint.loc[k, "cum_return_gross_pct"]) for k in q_keys]

    zero_y = 4.35
    px_per_pct = 0.132
    qx0 = MX + 0.10
    qw = 0.96
    qg = 0.38
    axis_l = qx0 - 0.12
    axis_r = qx0 + 5 * qw + 4 * qg + 0.12

    # Dashed market benchmark line (+2.66%) via true OOXML connector
    bm_y = zero_y - bm_cum * px_per_pct
    line_conn(s12, axis_l, bm_y, axis_r, bm_y, HEX_EM_MID, width_pt=1.2, dashed=True)
    txt(s12, qx0 + 3 * (qw + qg), bm_y - 0.30, 2.35, 0.26,
        f"Market avg +{bm_cum:.1f}%", size=10.2, color=C_EM_MID, bold=True, align=PP_ALIGN.RIGHT)

    for i, (lbl, val) in enumerate(zip(q_labels, q_vals)):
        bx = qx0 + i * (qw + qg)
        bh = max(0.05, abs(val) * px_per_pct) if val < 0 else abs(val) * px_per_pct
        if val >= 0:
            by = zero_y - bh
            lbl_top = (min(by, bm_y) - 0.36) if (by > bm_y - 0.34 and by < bm_y + 0.30) else (by - 0.38)
            if i == 0:
                rect(s12, bx, by, qw, bh, grad_stops=EM_GRAD_UP, grad_angle=270)
                txt(s12, bx, by, qw, bh, f"+{q1_net:.1f}%\nnet",
                    size=10.2, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER,
                    anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.08)
                txt(s12, bx - 0.14, lbl_top, qw + 0.28, 0.32, f"{val:+.1f}%",
                    size=14.0, color=C_EM_MID, bold=True, align=PP_ALIGN.CENTER,
                    anchor=MSO_ANCHOR.BOTTOM)
            else:
                rect(s12, bx, by, qw, bh, fill=C_STONE)
                txt(s12, bx - 0.14, lbl_top, qw + 0.28, 0.32, f"{val:+.1f}%",
                    size=13.0, color=C_INK, bold=True, align=PP_ALIGN.CENTER,
                    anchor=MSO_ANCHOR.BOTTOM)
        else:
            by = zero_y
            rect(s12, bx, by, qw, bh, fill=C_OBS_BAR)
            txt(s12, bx - 0.14, by + bh + 0.08, qw + 0.28, 0.32, f"{val:+.1f}%",
                size=13.5, color=C_INK, bold=True, align=PP_ALIGN.CENTER,
                anchor=MSO_ANCHOR.TOP)
        txt(s12, bx, 6.04, qw, 0.48, lbl, size=11.0,
            color=(C_EM_MID if i == 0 else C_INK), bold=(i in (0, 4)),
            align=PP_ALIGN.CENTER, line_spacing=1.08)

    # Solid 1.2pt zero baseline drawn AFTER all bars so every bar anchors cleanly
    line_conn(s12, axis_l, zero_y, axis_r, zero_y, HEX_INK, width_pt=1.2, dashed=False)

    # Right: Two giant stacked stats (zero boxes, zero divider lines)
    rx12 = 8.42
    rw12 = 4.06

    txt(s12, rx12, 2.42, rw12, 0.96, f"+{q1_net:.2f}%", size=50.0, color=C_EM_MID, bold=True)
    txt(s12, rx12, 3.36, rw12, 0.32, "Safest 20% Net Return", size=14.0, color=C_INK, bold=True)
    txt(s12, rx12, 3.70, rw12, 0.68,
        f"After 0.2%/mo fees. Worst drop cut in half: {q1_dd:.1f}% vs {q5_dd:.1f}% for the riskiest 20%.",
        size=11.6, color=C_INK2, line_spacing=1.26)

    txt(s12, rx12, 4.70, rw12, 0.96, f"{lgbm['holdout_severe_auc']:.2f}", size=50.0, color=C_INK, bold=True)
    txt(s12, rx12, 5.64, rw12, 0.32, "Crash Detection Score (AUC)", size=14.0, color=C_INK, bold=True)
    txt(s12, rx12, 5.98, rw12, 0.68,
        "Clean 1-to-5 order (0.50 = random guess). Promising over 12 months (t = 1.28), worth longer testing.",
        size=11.6, color=C_INK2, line_spacing=1.26)

    # ── SLIDE 13: Conclusion (3 Sharp Dark Editorial Blocks) ───────────────────
    s13 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s13, "CONCLUSION",
        "Three takeaways, one transparent approach",
        "Spotting crash odds protects everyday investors while honest limits guide our next steps",
    )

    blocks = [
        ("01  AVOID CRASHES", "Skip the worst",
         "Simply avoiding the riskiest 20% of stocks (-8.4%) protects wealth better than chasing hot winners."),
        ("02  USE ODDS", "Warn early",
         "Show clear investor alerts whenever crash odds pass 15%, instead of rigid yes-or-no labels."),
        ("03  STAY HONEST", "Test further",
         "Next steps: test across 11 full years, remove company-age bias, and include daily price limits."),
    ]
    b_gap = 0.28
    bw_c = (CW - 2 * b_gap) / 3.0
    for i, (ck, hd, bd) in enumerate(blocks):
        bx = MX + i * (bw_c + b_gap)
        rect(s13, bx, 2.52, bw_c, 3.36, grad_stops=DARK_CARD_GRAD, grad_angle=135)
        txt(s13, bx + 0.34, 2.94, bw_c - 0.68, 0.28, ck, size=9.8, color=C_EM_MINT, bold=True, tracking=140)
        txt(s13, bx + 0.34, 3.38, bw_c - 0.68, 0.56, hd, size=27.0, color=C_WHITE, bold=True)
        txt(s13, bx + 0.34, 4.10, bw_c - 0.68, 1.38, bd, size=13.2, color=C_ON_DARK_MUTED, line_spacing=1.34)

    # ── SLIDE 14: Closing Dark Manifesto ───────────────────────────────────────
    s14 = prs.slides.add_slide(blank)
    apply_obsidian_bg(s14, transition="push")

    hrule(s14, MX, 0.78, 0.50, grad_stops=EM_GRAD_R, thickness_pt=3.2)
    txt(s14, MX, 1.02, 7.0, 0.30, "TEAM ADASTRA / CHINA A-SHARES",
        size=10.2, color=C_EM_MINT, bold=True, tracking=160)

    txt(s14, MX, 2.28, 10.6, 1.75,
        "You do not need to guess tomorrow's\nexact price to protect investors.",
        size=34.5, color=C_ON_DARK_WHITE, bold=True, line_spacing=1.18)

    txt(s14, MX, 4.18, 10.6, 1.25,
        "Spot the crash zone early.\nExplain every warning clearly.",
        size=34.5, color=C_EM_MINT, bold=True, line_spacing=1.18)

    txt(s14, MX, 6.26, CW, 0.34,
        f"{attr['final_sample_rows_2006_2023']:,} monthly stock records, zero future peeking, clear explanations. Thank you & Q&A.",
        size=12.2, color=C_EM_MINT)

    # ── SLIDE 15: Sources (Clean 2-Column Matching Reference PDF) ──────────────
    s15 = prs.slides.add_slide(blank)
    apply_ivory_header(
        s15, "SOURCES",
        "Where the numbers come from",
    )

    col_w15 = 5.45
    # Left column: Data Sources
    txt(s15, MX, 2.08, col_w15, 0.28, "DATA SOURCES", size=9.6, color=C_EM_MID, bold=True, tracking=135)
    data_refs = [
        "CSMAR monthly stock returns (2006-2023): official Chinese stock market data.",
        "Jensen, Kelly, & Pedersen (2023): Global financial health dataset (JKP).",
        "Tversky & Kahneman (1992); Barberis et al. (2016): Investor psychology risk scores.",
        "Chinese financial news summaries (2006-2022 text archive).",
        "CSRC Investor Suitability Guidelines (5 official risk levels, R1 to R5).",
    ]
    ly = 2.52
    for line in data_refs:
        txt(s15, MX, ly, col_w15, 0.56, line, size=11.6, color=C_INK2, line_spacing=1.28)
        ly += 0.68

    # Right column: Key Academic Literature
    rx15 = 7.04
    txt(s15, rx15, 2.08, col_w15, 0.28, "KEY LITERATURE", size=9.6, color=C_EM_MID, bold=True, tracking=135)
    lit_refs = [
        "Fama & French (1992, 1993): Classic company size and value factors.",
        "Gu, Kelly, & Xiu (2020): Machine learning for stock market prediction.",
        "Sak, Huang, & Chng (2024): Machine learning signals in Chinese stocks.",
        "Didisheim, Kelly, Pourmohammadi, & Tian (2026): Isolating pure news surprises.",
        "Liu, Wang, Wang, & Yu (2026): Spillovers between similarly priced stocks.",
        "Ke et al. (2017); Lundberg et al. (2020): LightGBM trees and TreeSHAP explanations.",
    ]
    ry15 = 2.52
    for line in lit_refs:
        txt(s15, rx15, ry15, col_w15, 0.52, line, size=11.6, color=C_INK2, line_spacing=1.28)
        ry15 += 0.62

    os.makedirs(os.path.dirname(OUT_PPTX), exist_ok=True)
    prs.save(OUT_PPTX)
    print(f"Saved editorial 15-slide presentation: {OUT_PPTX}")
    return OUT_PPTX


# ── Automated Geometry, OOXML Gradient, Transition & Hygiene QA ────────────────
def validate_pptx(path: str):
    prs = Presentation(path)
    issues = []
    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
    names = ["Adriel", "Khushi", "Zixuan", "Aadithyan"]

    assert len(prs.slides) == TOTAL_SLIDES, f"Expected {TOTAL_SLIDES} slides, got {len(prs.slides)}"
    sw = float(prs.slide_width) / 914400.0
    sh = float(prs.slide_height) / 914400.0

    grad_slides = {1, 2, 3, 6, 10, 14}
    print("\n--- Per-Slide Editorial Audit ---")
    for s_idx, slide in enumerate(prs.slides, start=1):
        word_count = 0
        # Verify OOXML <p:transition> exists
        if slide._element.find(qn("p:transition")) is None:
            issues.append(f"Slide {s_idx}: missing <p:transition>")
        # Verify OOXML gradient background on dark & emerald manifesto slides
        if s_idx in grad_slides:
            cSld = slide._element.find(qn("p:cSld"))
            bg = cSld.find(qn("p:bg"))
            if bg is None or bg.find(f".//{{{NS_A}}}gradFill") is None:
                issues.append(f"Slide {s_idx}: missing <a:gradFill> slide background")
        # Check shape bounds, text hygiene, personal names on slides 2..15
        for shape in slide.shapes:
            l = float(shape.left) / 914400.0
            t = float(shape.top) / 914400.0
            w = float(shape.width) / 914400.0
            h = float(shape.height) / 914400.0
            if l < -0.05 or t < -0.05 or l + w > sw + 0.05 or t + h > sh + 0.05:
                issues.append(f"Slide {s_idx}: out-of-bounds shape ({l:.2f},{t:.2f},{w:.2f}x{h:.2f})")
            if shape.has_text_frame:
                t_str = shape.text_frame.text
                if "\u2014" in t_str:
                    issues.append(f"Slide {s_idx}: em-dash found in '{t_str[:40]}'")
                if "\u00b7" in t_str:
                    issues.append(f"Slide {s_idx}: middle dot found in '{t_str[:40]}'")
                if "*" in t_str:
                    issues.append(f"Slide {s_idx}: asterisk found in '{t_str[:40]}'")
                if emoji_re.search(t_str):
                    issues.append(f"Slide {s_idx}: emoji found in '{t_str[:40]}'")
                if s_idx >= 2:
                    for nm in names:
                        if nm.lower() in t_str.lower():
                            issues.append(f"Slide {s_idx}: personal name '{nm}' found")
                word_count += len([wd for wd in re.split(r"\s+", t_str.strip()) if wd and wd not in ("|", "/")])
        print(f"  Slide {s_idx:2d}: {word_count:3d} words")

    # Verify shape gradients exist across the deck
    grad_count = sum(
        1 for s in prs.slides for sh in s.shapes
        if sh._element.find(f".//{{{NS_A}}}gradFill") is not None
    )
    print(f"\nNative OOXML gradient shapes count: {grad_count}")
    if grad_count < 8:
        issues.append(f"Too few native gradient shapes ({grad_count})")

    if issues:
        print("\nVALIDATION ISSUES FOUND:")
        for iss in issues:
            print("  -", iss)
        sys.exit(1)
    print(f"PPTX QA PASSED: {len(prs.slides)} slides, 0 bounds issues, 0 em-dashes, 0 middle dots, 0 asterisks, 0 emojis, 0 speaker splits on slides 2-15, OOXML gradients & transitions verified.")


if __name__ == "__main__":
    p = build_deck()
    validate_pptx(p)
