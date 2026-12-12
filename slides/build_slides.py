"""Build the presentation (`slides/presentation.pptx`) in a clean, light, human-readable style.

Design system (matched to user's personal deck aesthetic):
  - Soft airy ice-blue canvas (#E7E9F3), clean Arial typography, zero AI card clutter
  - Top-left royal-blue slide badge (#2B55F0) + subtle neumorphic accent circles + bold black title
  - Zero false institutional logos or repeating footers; generous whitespace
  - Strictly < 1,000 visible characters per slide + detailed Speaker Notes
  - Slide 3 preserves click-by-click Fade-In animations (<p:timing>) across the rounded pipeline map

Current build scope: Complete 10-slide presentation (Slides 1–10).

Usage:
  uv run python slides/build_slides.py
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.presentation import Presentation as PresentationType
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "results" / "figures"
SLIDES_DIR = Path(__file__).resolve().parent
OUT_PPTX = SLIDES_DIR / "presentation.pptx"

# --- Visual Tokens (Matched to Personal Reference Deck) ---
BG_ICE = RGBColor(0xE7, 0xE9, 0xF3)      # Soft pale ice-blue slide canvas
NEU_LIGHT = RGBColor(0xF1, 0xF3, 0xFA)   # Soft neumorphic floating circles
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ROW_ALT = RGBColor(0xF3, 0xF6, 0xFC)

ROYAL = RGBColor(0x2B, 0x55, 0xF0)       # Primary royal-blue badge & accents
HERO_BLUE = RGBColor(0x3B, 0x6C, 0xE3)   # Cover emblem stroke blue
ROYAL_DARK = RGBColor(0x1D, 0x3F, 0x9E)  # Deep readable blue label text
TBL_HDR = RGBColor(0xB8, 0xCB, 0xEF)     # Soft blue table header (ref_5 style)
STEP_HDR = RGBColor(0xD3, 0xE0, 0xFA)    # Soft blue step-card header
BLUE_BODY = RGBColor(0xF5, 0xF8, 0xFE)   # Light step-card body

BLACK = RGBColor(0x00, 0x00, 0x00)       # Crisp slide titles & primary text
CHARCOAL = RGBColor(0x3B, 0x3B, 0x3B)    # Cover hero title charcoal
SLATE = RGBColor(0x4A, 0x55, 0x68)       # Muted captions / subtitles
BORDER_DARK = RGBColor(0x33, 0x41, 0x55) # Crisp thin table borders
BORDER_SOFT = RGBColor(0xCB, 0xD5, 0xE1)

RED = RGBColor(0xCC, 0x00, 0x00)         # Key takeaways & high-severity edges
RED_BG = RGBColor(0xFC, 0xEE, 0xEE)
AMBER = RGBColor(0xC2, 0x65, 0x06)       # Moderate bias edges & callouts
AMBER_BG = RGBColor(0xFE, 0xF5, 0xE7)
GREEN = RGBColor(0x1B, 0x6B, 0x33)       # Sealed eval / verified steps (ref_70 style)
GREEN_HDR = RGBColor(0xC6, 0xE0, 0xB4)
GREEN_BG = RGBColor(0xEB, 0xF6, 0xEE)

FONT_MAIN = "Arial"
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
MAX_CHARS_PER_SLIDE = 1000


# --- Core OOXML & Shape Helpers ---


def _strip_shadow(shape: Any) -> None:
    shape.shadow.inherit = False
    spPr = shape._element.spPr
    effectLst = spPr.find(qn("a:effectLst"))
    if effectLst is not None:
        spPr.remove(effectLst)
    spPr.append(OxmlElement("a:effectLst"))


def _add_soft_shadow(
    shape: Any,
    blur_pt: float = 12.0,
    dist_pt: float = 4.0,
    alpha_pct: int = 32,
    hex_color: str = "8FA0C4",
) -> None:
    """Apply a soft cool-slate drop shadow matching the neumorphic circles in the reference deck."""
    shape.shadow.inherit = False
    spPr = shape._element.spPr
    existing = spPr.find(qn("a:effectLst"))
    if existing is not None:
        spPr.remove(existing)
    blur_emu = int(round(blur_pt * 12700))
    dist_emu = int(round(dist_pt * 12700))
    alpha_val = int(round(alpha_pct * 1000))
    eff = parse_xml(
        f'<a:effectLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f'  <a:outerShdw blurRad="{blur_emu}" dist="{dist_emu}" dir="3600000" algn="ctr" rotWithShape="0">'
        f'    <a:srgbClr val="{hex_color}"><a:alpha val="{alpha_val}"/></a:srgbClr>'
        f'  </a:outerShdw>'
        f'</a:effectLst>'
    )
    spPr.append(eff)


def _new_slide(prs: PresentationType) -> Any:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG_ICE
    return slide


def _set_notes(slide: Any, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def _add_circle(
    slide: Any,
    cx: float,
    cy: float,
    diam: float,
    fill_color: RGBColor,
    line_color: RGBColor | None = None,
    line_pt: float = 1.0,
    shadow: bool = True,
    blur_pt: float = 12.0,
    dist_pt: float = 4.0,
    alpha_pct: int = 32,
) -> Any:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(cx - diam / 2.0),
        Inches(cy - diam / 2.0),
        Inches(diam),
        Inches(diam),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    if shadow:
        _add_soft_shadow(shape, blur_pt=blur_pt, dist_pt=dist_pt, alpha_pct=alpha_pct)
    else:
        _strip_shadow(shape)
    return shape


def _add_round_rect(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor | None,
    line_color: RGBColor | None = None,
    line_pt: float = 1.5,
    radius: float = 0.08,
    shadow: bool = False,
) -> Any:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.adjustments[0] = radius
    if fill_color is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    if shadow:
        _add_soft_shadow(shape, blur_pt=8.0, dist_pt=2.5, alpha_pct=20)
    else:
        _strip_shadow(shape)
    return shape


def _add_textbox(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str = "",
    font_size: float = 13.0,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = BLACK,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    line_spacing: float = 1.18,
    margin_lr: float = 0.02,
    margin_tb: float = 0.02,
) -> Any:
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(margin_lr)
    tf.margin_right = Inches(margin_lr)
    tf.margin_top = Inches(margin_tb)
    tf.margin_bottom = Inches(margin_tb)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    if text:
        run = p.add_run()
        run.text = text
        run.font.name = FONT_MAIN
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return box


def _add_rich_line(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    segments: Sequence[tuple[str, bool, RGBColor]],
    font_size: float = 13.5,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    line_spacing: float = 1.22,
) -> Any:
    """Single paragraph built from styled `(text, bold, color)` segments (like ref_5 bottom line)."""
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    for txt, is_bold, col in segments:
        run = p.add_run()
        run.text = txt
        run.font.name = FONT_MAIN
        run.font.size = Pt(font_size)
        run.font.bold = is_bold
        run.font.color.rgb = col
    return box


def _add_slide_chrome(slide: Any, slide_num: int, title: str) -> None:
    """Top-left royal-blue badge + two subtle neumorphic dots + crisp bold black Arial title."""
    # Two subtle pale neumorphic circles tucked underneath the badge
    _add_circle(
        slide,
        cx=0.28,
        cy=1.14,
        diam=0.44,
        fill_color=NEU_LIGHT,
        line_color=WHITE,
        line_pt=1.0,
        blur_pt=8.0,
        dist_pt=3.0,
        alpha_pct=30,
    )
    _add_circle(
        slide,
        cx=0.79,
        cy=1.12,
        diam=0.20,
        fill_color=NEU_LIGHT,
        line_color=WHITE,
        line_pt=0.75,
        blur_pt=6.0,
        dist_pt=2.0,
        alpha_pct=25,
    )
    # Royal-blue slide number badge
    badge = _add_circle(
        slide,
        cx=0.62,
        cy=0.58,
        diam=0.74,
        fill_color=ROYAL,
        line_color=None,
        blur_pt=10.0,
        dist_pt=3.5,
        alpha_pct=36,
    )
    tf = badge.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.0)
    tf.margin_right = Inches(0.0)
    tf.margin_top = Inches(0.0)
    tf.margin_bottom = Inches(0.0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(slide_num)
    r.font.name = FONT_MAIN
    r.font.size = Pt(17.5)
    r.font.color.rgb = WHITE

    # Crisp black Arial title directly beside badge
    _add_textbox(
        slide,
        left=1.16,
        top=0.35,
        width=11.6,
        height=0.50,
        text=title,
        font_size=20.0,
        bold=True,
        color=BLACK,
    )


def _add_step_card(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    header_text: str,
    body_text: str,
    border_color: RGBColor = ROYAL,
    header_fill: RGBColor = STEP_HDR,
    body_fill: RGBColor = BLUE_BODY,
    header_text_color: RGBColor = ROYAL_DARK,
    header_h: float = 0.44,
    body_font_size: float = 12.0,
) -> None:
    """Clean rounded step card inspired by ref_70.png (colored header band + crisp body)."""
    _add_round_rect(
        slide,
        left=left,
        top=top,
        width=width,
        height=height,
        fill_color=body_fill,
        line_color=border_color,
        line_pt=1.6,
        radius=0.10,
    )
    hdr = _add_round_rect(
        slide,
        left=left + 0.05,
        top=top + 0.05,
        width=width - 0.10,
        height=header_h,
        fill_color=header_fill,
        line_color=None,
        radius=0.18,
    )
    tf_h = hdr.text_frame
    tf_h.word_wrap = True
    tf_h.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf_h.margin_left = Inches(0.06)
    tf_h.margin_right = Inches(0.06)
    p_h = tf_h.paragraphs[0]
    p_h.alignment = PP_ALIGN.CENTER
    r_h = p_h.add_run()
    r_h.text = header_text
    r_h.font.name = FONT_MAIN
    r_h.font.size = Pt(12.2)
    r_h.font.bold = True
    r_h.font.color.rgb = header_text_color

    body_box = slide.shapes.add_textbox(
        Inches(left + 0.12),
        Inches(top + header_h + 0.14),
        Inches(width - 0.24),
        Inches(height - header_h - 0.24),
    )
    tf_b = body_box.text_frame
    tf_b.word_wrap = True
    tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf_b.margin_left = Inches(0.02)
    tf_b.margin_right = Inches(0.02)
    p_b = tf_b.paragraphs[0]
    p_b.alignment = PP_ALIGN.CENTER
    p_b.line_spacing = 1.24
    r_b = p_b.add_run()
    r_b.text = body_text
    r_b.font.name = FONT_MAIN
    r_b.font.size = Pt(body_font_size)
    r_b.font.color.rgb = BLACK


def _add_curved_arrow(
    slide: Any,
    x1: float,
    y1: float,
    cx1: float,
    cy1: float,
    cx2: float,
    cy2: float,
    x2: float,
    y2: float,
    color: RGBColor = ROYAL,
    pt: float = 2.4,
    dashed: bool = False,
    arrow_end: bool = True,
) -> Any:
    """Smooth rounded cubic Bezier curved arrow via native OOXML <a:custGeom>."""
    min_x = min(x1, cx1, cx2, x2)
    max_x = max(x1, cx1, cx2, x2)
    min_y = min(y1, cy1, cy2, y2)
    max_y = max(y1, cy1, cy2, y2)
    w_in = max(max_x - min_x, 0.08)
    h_in = max(max_y - min_y, 0.08)

    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(min_x),
        Inches(min_y),
        Inches(w_in),
        Inches(h_in),
    )
    emu = 914400.0
    w_emu = max(int(round(w_in * emu)), 1)
    h_emu = max(int(round(h_in * emu)), 1)

    def _pt(px: float, py: float) -> tuple[int, int]:
        return (int(round((px - min_x) * emu)), int(round((py - min_y) * emu)))

    p1x, p1y = _pt(x1, y1)
    c1x, c1y = _pt(cx1, cy1)
    c2x, c2y = _pt(cx2, cy2)
    p2x, p2y = _pt(x2, y2)

    cust_geom = parse_xml(
        f'<a:custGeom xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f'  <a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
        f'  <a:rect l="l" t="t" r="r" b="b"/>'
        f'  <a:pathLst>'
        f'    <a:path w="{w_emu}" h="{h_emu}" fill="none">'
        f'      <a:moveTo><a:pt x="{p1x}" y="{p1y}"/></a:moveTo>'
        f'      <a:cubicBezTo>'
        f'        <a:pt x="{c1x}" y="{c1y}"/>'
        f'        <a:pt x="{c2x}" y="{c2y}"/>'
        f'        <a:pt x="{p2x}" y="{p2y}"/>'
        f'      </a:cubicBezTo>'
        f'    </a:path>'
        f'  </a:pathLst>'
        f'</a:custGeom>'
    )
    spPr = shape._element.spPr
    prst = spPr.find(qn("a:prstGeom"))
    if prst is not None:
        prst.addnext(cust_geom)
        spPr.remove(prst)
    else:
        spPr.append(cust_geom)

    shape.fill.background()
    shape.line.color.rgb = color
    shape.line.width = Pt(pt)
    ln = shape.line._get_or_add_ln()
    ln.set("cap", "rnd")
    if dashed:
        dash = OxmlElement("a:prstDash")
        dash.set("val", "dash")
        ln.append(dash)
    if arrow_end:
        tail = OxmlElement("a:tailEnd")
        tail.set("type", "triangle")
        tail.set("w", "sm" if pt >= 5.0 else "med")
        tail.set("len", "sm" if pt >= 5.0 else "med")
        ln.append(tail)
    _strip_shadow(shape)
    return shape


def _add_node_circle(
    slide: Any,
    cx: float,
    cy: float,
    diam: float,
    title: str,
    subtitle: str = "",
    border_color: RGBColor = ROYAL,
    border_pt: float = 2.6,
    fill_color: RGBColor = WHITE,
    title_color: RGBColor = BLACK,
    dashed: bool = False,
) -> Any:
    """Clean white circular pipeline node with subtle elevation on the ice-blue canvas."""
    shape = _add_circle(
        slide,
        cx=cx,
        cy=cy,
        diam=diam,
        fill_color=fill_color,
        line_color=border_color,
        line_pt=border_pt,
        shadow=True,
        blur_pt=7.0,
        dist_pt=2.5,
        alpha_pct=22,
    )
    if dashed:
        ln = shape.line._get_or_add_ln()
        prst_dash = OxmlElement("a:prstDash")
        prst_dash.set("val", "dash")
        ln.append(prst_dash)

    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    p1.line_spacing = 1.04
    r1 = p1.add_run()
    r1.text = title
    r1.font.name = FONT_MAIN
    r1.font.size = Pt(12.2 if len(title) <= 6 else 10.6)
    r1.font.bold = True
    r1.font.color.rgb = title_color

    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        p2.line_spacing = 1.04
        p2.space_before = Pt(1.5)
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(8.8)
        r2.font.color.rgb = SLATE
    return shape


def _add_step_badge(
    slide: Any,
    cx: float,
    cy: float,
    num_text: str,
    fill_color: RGBColor,
    diam: float = 0.28,
) -> Any:
    shape = _add_circle(
        slide,
        cx=cx,
        cy=cy,
        diam=diam,
        fill_color=fill_color,
        line_color=WHITE,
        line_pt=1.0,
        shadow=False,
    )
    tf = shape.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.0)
    tf.margin_right = Inches(0.0)
    tf.margin_top = Inches(0.0)
    tf.margin_bottom = Inches(0.0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = num_text
    r.font.name = FONT_MAIN
    r.font.size = Pt(9.5)
    r.font.bold = True
    r.font.color.rgb = WHITE
    return shape


def _add_callout_card(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    num_text: str,
    title: str,
    sev_tag: str,
    body: str,
    accent: RGBColor,
    bg_color: RGBColor,
) -> list[Any]:
    """Rounded numbered note card at bottom of Slide 3 (animates in with its graph click)."""
    card = _add_round_rect(
        slide,
        left=left,
        top=top,
        width=width,
        height=height,
        fill_color=bg_color,
        line_color=accent,
        line_pt=1.4,
        radius=0.12,
        shadow=False,
    )
    badge = _add_step_badge(slide, left + 0.26, top + 0.27, num_text, fill_color=accent, diam=0.26)
    head = _add_textbox(
        slide,
        left + 0.45,
        top + 0.14,
        width - 1.24,
        0.26,
        text=title,
        font_size=10.8,
        bold=True,
        color=BLACK,
    )
    tag = _add_textbox(
        slide,
        left + width - 0.84,
        top + 0.15,
        0.74,
        0.24,
        text=sev_tag,
        font_size=8.6,
        bold=True,
        color=accent,
        align=PP_ALIGN.RIGHT,
    )
    txt = _add_textbox(
        slide,
        left + 0.14,
        top + 0.45,
        width - 0.24,
        height - 0.50,
        text=body,
        font_size=9.9,
        color=CHARCOAL,
        line_spacing=1.18,
    )
    return [card, badge, head, tag, txt]


def _add_click_fade_animations(slide: Any, click_groups: Sequence[Sequence[int]]) -> None:
    """Inject native ECMA-376 PowerPoint click-by-click Fade-In animations (<p:timing>)."""
    valid_groups = [[int(sid) for sid in grp] for grp in click_groups if grp]
    if not valid_groups:
        return

    nid = 3
    group_xml_parts: list[str] = []
    for grp in valid_groups:
        g_outer = nid
        g_inner = nid + 1
        nid += 2
        eff_parts: list[str] = []
        for idx, spid in enumerate(grp):
            c_par = nid
            c_set = nid + 1
            c_anim = nid + 2
            nid += 3
            node_type = "clickEffect" if idx == 0 else "withEffect"
            eff_parts.append(
                f'<p:par>'
                f'  <p:cTn id="{c_par}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" nodeType="{node_type}">'
                f'    <p:stCondLst><p:cond delay="0"/></p:stCondLst>'
                f'    <p:childTnLst>'
                f'      <p:set>'
                f'        <p:cBhvr>'
                f'          <p:cTn id="{c_set}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f'          <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
                f'          <p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>'
                f'        </p:cBhvr>'
                f'        <p:to><p:strVal val="visible"/></p:to>'
                f'      </p:set>'
                f'      <p:animEffect transition="in" filter="fade">'
                f'        <p:cBhvr>'
                f'          <p:cTn id="{c_anim}" dur="350"/>'
                f'          <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
                f'        </p:cBhvr>'
                f'      </p:animEffect>'
                f'    </p:childTnLst>'
                f'  </p:cTn>'
                f'</p:par>'
            )
        group_xml_parts.append(
            f'<p:par>'
            f'  <p:cTn id="{g_outer}" fill="hold">'
            f'    <p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
            f'    <p:childTnLst>'
            f'      <p:par>'
            f'        <p:cTn id="{g_inner}" fill="hold">'
            f'          <p:stCondLst><p:cond delay="0"/></p:stCondLst>'
            f'          <p:childTnLst>{"".join(eff_parts)}</p:childTnLst>'
            f'        </p:cTn>'
            f'      </p:par>'
            f'    </p:childTnLst>'
            f'  </p:cTn>'
            f'</p:par>'
        )

    timing_xml = (
        '<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
        '          xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '  <p:tnLst>'
        '    <p:par>'
        '      <p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">'
        '        <p:childTnLst>'
        '          <p:seq concurrent="1" nextAc="seek">'
        '            <p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
        f'              <p:childTnLst>{"".join(group_xml_parts)}</p:childTnLst>'
        '            </p:cTn>'
        '            <p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        '            <p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
        '          </p:seq>'
        '        </p:childTnLst>'
        '      </p:cTn>'
        '    </p:par>'
        '  </p:tnLst>'
        '</p:timing>'
    )
    timing_el = parse_xml(timing_xml)
    sld = slide._element
    existing = sld.find(qn("p:timing"))
    if existing is not None:
        sld.remove(existing)
    ext_lst = sld.find(qn("p:extLst"))
    if ext_lst is not None:
        ext_lst.addprevious(timing_el)
    else:
        sld.append(timing_el)


def _set_cell_grid_border(cell: Any, hex_color: str = "334155", width_emu: int = 9525) -> None:
    """Crisp thin 0.75pt grid border around a table cell (ref_5.png clean table look)."""
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("lnL", "lnR", "lnT", "lnB"):
        existing = tcPr.find(qn(f"a:{tag}"))
        if existing is not None:
            tcPr.remove(existing)
        ln = OxmlElement(f"a:{tag}")
        ln.set("w", str(width_emu))
        solid = OxmlElement("a:solidFill")
        clr = OxmlElement("a:srgbClr")
        clr.set("val", hex_color)
        solid.append(clr)
        ln.append(solid)
        tcPr.append(ln)


def _add_clean_table(
    slide: Any,
    left: float,
    top: float,
    width: float,
    col_widths: Sequence[float],
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    font_size: float = 12.2,
    header_height: float = 0.50,
    row_height: float = 0.68,
    aligns: Sequence[PP_ALIGN] | None = None,
    bold_col0: bool = True,
    col0_color: RGBColor = ROYAL_DARK,
) -> Any:
    """Reference-style light grid table (soft blue header #B8CBEF + crisp 0.75pt grid borders)."""
    n_rows = len(rows) + 1
    n_cols = len(headers)
    total_h = header_height + row_height * len(rows)
    table_shape = slide.shapes.add_table(
        n_rows, n_cols, Inches(left), Inches(top), Inches(width), Inches(total_h)
    )
    tbl = table_shape.table
    tbl.first_row = False
    tbl.horz_banding = False
    tbl.vert_banding = False
    # Clear built-in PowerPoint tableStyleId so our explicit 0.75pt grid borders render crisply
    tblPr = tbl._tbl.tblPr
    if tblPr is not None:
        style_id = tblPr.find(qn("a:tableStyleId"))
        if style_id is not None:
            tblPr.remove(style_id)
    for j, cw in enumerate(col_widths):
        tbl.columns[j].width = Inches(cw)
    tbl.rows[0].height = Inches(header_height)
    for i in range(1, n_rows):
        tbl.rows[i].height = Inches(row_height)

    for j, htxt in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = TBL_HDR
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.12)
        cell.margin_right = Inches(0.12)
        _set_cell_grid_border(cell)
        p = cell.text_frame.paragraphs[0]
        p.alignment = aligns[j] if aligns else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_size + 0.4)
        r.font.bold = True
        r.font.color.rgb = BLACK

    for i, row_vals in enumerate(rows):
        bg = ROW_ALT if i % 2 == 0 else WHITE
        for j, val in enumerate(row_vals):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.12)
            cell.margin_right = Inches(0.12)
            _set_cell_grid_border(cell)
            p = cell.text_frame.paragraphs[0]
            p.alignment = aligns[j] if aligns else (PP_ALIGN.CENTER if j == 0 else PP_ALIGN.LEFT)
            p.line_spacing = 1.15
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_size)
            r.font.bold = bold_col0 and j == 0
            r.font.color.rgb = col0_color if (bold_col0 and j == 0) else BLACK
    return table_shape


def _add_status_pill(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    fill_color: RGBColor,
    border_color: RGBColor,
    text_color: RGBColor,
    font_size: float = 11.4,
) -> Any:
    """Compact rounded status badge for hypothesis verdicts (Supported / Falsified / Directional)."""
    pill = _add_round_rect(
        slide,
        left=left,
        top=top,
        width=width,
        height=height,
        fill_color=fill_color,
        line_color=border_color,
        line_pt=1.4,
        radius=0.35,
    )
    tf = pill.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.10)
    tf.margin_right = Inches(0.10)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = FONT_MAIN
    r.font.size = Pt(font_size)
    r.font.bold = True
    r.font.color.rgb = text_color
    return pill


def _add_bullets(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    items: Sequence[tuple[str, str]],
    font_size: float = 12.6,
    space_after: float = 11.0,
    bullet_color: RGBColor = ROYAL,
) -> Any:
    """Clean direct Arial bullets on the ice-blue canvas (matches ref_7.png style)."""
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = 1.22
        p.space_after = Pt(space_after)
        rb = p.add_run()
        rb.text = "• "
        rb.font.name = FONT_MAIN
        rb.font.size = Pt(font_size)
        rb.font.bold = True
        rb.font.color.rgb = bullet_color
        if lead:
            rl = p.add_run()
            rl.text = lead + " "
            rl.font.name = FONT_MAIN
            rl.font.size = Pt(font_size)
            rl.font.bold = True
            rl.font.color.rgb = BLACK
        rt = p.add_run()
        rt.text = body
        rt.font.name = FONT_MAIN
        rt.font.size = Pt(font_size)
        rt.font.color.rgb = BLACK
    return box


def _add_figure_card(
    slide: Any,
    img_path: Path,
    left: float,
    top: float,
    width: float,
    height: float,
    crop_x: tuple[int, int] | None = None,
    pad_in: float = 0.12,
) -> None:
    """Place a crisp Recharts figure (optionally horizontally cropped & auto-trimmed) in a white frame."""
    _add_round_rect(
        slide,
        left=left,
        top=top,
        width=width,
        height=height,
        fill_color=WHITE,
        line_color=BORDER_SOFT,
        line_pt=1.1,
        radius=0.04,
        shadow=True,
    )
    with Image.open(img_path) as raw_im:
        im = raw_im.convert("RGB")
        if crop_x is not None:
            x0, x1 = crop_x
            im = im.crop((x0, 0, x1, im.height))
            arr = np.asarray(im)
            nonwhite = (arr < 248).any(axis=2)
            rows = np.where(nonwhite.any(axis=1))[0]
            cols = np.where(nonwhite.any(axis=0))[0]
            if len(rows) > 0 and len(cols) > 0:
                pad_px = 28
                y_a = max(int(rows[0]) - pad_px, 0)
                y_b = min(int(rows[-1]) + pad_px + 1, im.height)
                x_a = max(int(cols[0]) - pad_px, 0)
                x_b = min(int(cols[-1]) + pad_px + 1, im.width)
                im = im.crop((x_a, y_a, x_b, y_b))
        iw, ih = im.size
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        buf.seek(0)

    avail_w = width - 2.0 * pad_in
    avail_h = height - 2.0 * pad_in
    ratio = iw / ih
    pic_w = avail_w
    pic_h = pic_w / ratio
    if pic_h > avail_h:
        pic_h = avail_h
        pic_w = pic_h * ratio
    px = left + (width - pic_w) / 2.0
    py = top + (height - pic_h) / 2.0
    slide.shapes.add_picture(buf, Inches(px), Inches(py), width=Inches(pic_w), height=Inches(pic_h))


def _add_verdict_card(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    header_text: str,
    body_text: str,
    accent: RGBColor,
    bg_color: RGBColor,
) -> None:
    """Compact rounded result card for Slide 5 side-by-side H1a / H1b summary."""
    _add_round_rect(
        slide,
        left=left,
        top=top,
        width=width,
        height=height,
        fill_color=bg_color,
        line_color=accent,
        line_pt=1.5,
        radius=0.10,
    )
    _add_textbox(
        slide,
        left=left + 0.16,
        top=top + 0.10,
        width=width - 0.32,
        height=0.30,
        text=header_text,
        font_size=12.0,
        bold=True,
        color=accent,
    )
    _add_textbox(
        slide,
        left=left + 0.16,
        top=top + 0.42,
        width=width - 0.32,
        height=height - 0.50,
        text=body_text,
        font_size=11.3,
        color=BLACK,
        line_spacing=1.20,
    )


def _draw_cover_emblem(slide: Any, cx: float, cy: float) -> None:
    """Minimalist blue vector emblem (Essay + 3 Rubric Signal Branches) echoing ref_1.png."""
    # Rounded essay card outline
    doc_w, doc_h = 1.48, 1.92
    doc_l = cx - 1.10
    doc_t = cy - doc_h / 2.0
    _add_round_rect(
        slide,
        left=doc_l,
        top=doc_t,
        width=doc_w,
        height=doc_h,
        fill_color=None,
        line_color=HERO_BLUE,
        line_pt=5.5,
        radius=0.14,
    )
    # 3 clean rubric bars inside the essay card
    bar_widths = (0.94, 0.72, 0.86)
    for idx, bw in enumerate(bar_widths):
        by = doc_t + 0.42 + idx * 0.48
        _add_round_rect(
            slide,
            left=doc_l + 0.27,
            top=by,
            width=bw,
            height=0.14,
            fill_color=HERO_BLUE,
            line_color=None,
            radius=0.50,
        )

    # 3 signal branches extending right to crisp circular evaluation nodes (like ref_1.png!)
    branch_x1 = doc_l + doc_w + 0.06
    nodes = [
        (cy - 0.62, cx + 1.04, cy - 0.78),
        (cy,        cx + 1.18, cy),
        (cy + 0.62, cx + 1.04, cy + 0.78),
    ]
    for y_start, nx, ny in nodes:
        mid_x = branch_x1 + 0.34
        _add_curved_arrow(
            slide,
            x1=branch_x1,
            y1=y_start,
            cx1=mid_x,
            cy1=y_start,
            cx2=mid_x,
            cy2=ny,
            x2=nx - 0.16,
            y2=ny,
            color=HERO_BLUE,
            pt=5.2,
            arrow_end=False,
        )
        _add_circle(
            slide,
            cx=nx,
            cy=ny,
            diam=0.34,
            fill_color=HERO_BLUE,
            line_color=None,
            shadow=False,
        )


# --- Slide Builders (Slides 1–4) ---


def build_slide_01(prs: PresentationType) -> None:
    """Slide 1: Clean Neumorphic Cover (Matches ref_1.png, Zero Institutional Logos)."""
    slide = _new_slide(prs)

    # Large soft pale hero circle on the left + emblem
    _add_circle(
        slide,
        cx=3.14,
        cy=3.55,
        diam=4.68,
        fill_color=NEU_LIGHT,
        line_color=WHITE,
        line_pt=1.5,
        blur_pt=24.0,
        dist_pt=10.0,
        alpha_pct=28,
    )
    _draw_cover_emblem(slide, cx=3.14, cy=3.55)

    # Floating accent circles mirroring ref_1.png balance
    _add_circle(slide, cx=1.08, cy=1.42, diam=1.10, fill_color=ROYAL, blur_pt=14.0, dist_pt=5.0, alpha_pct=36)
    _add_circle(slide, cx=2.36, cy=6.42, diam=0.72, fill_color=ROYAL, blur_pt=12.0, dist_pt=4.0, alpha_pct=34)
    _add_circle(slide, cx=5.64, cy=1.95, diam=0.32, fill_color=ROYAL, blur_pt=8.0, dist_pt=3.0, alpha_pct=32)
    _add_circle(
        slide,
        cx=4.74,
        cy=5.56,
        diam=1.54,
        fill_color=NEU_LIGHT,
        line_color=WHITE,
        line_pt=1.2,
        blur_pt=18.0,
        dist_pt=8.0,
        alpha_pct=28,
    )
    _add_circle(
        slide,
        cx=12.35,
        cy=1.42,
        diam=0.42,
        fill_color=NEU_LIGHT,
        line_color=WHITE,
        line_pt=1.0,
        blur_pt=8.0,
        dist_pt=3.0,
        alpha_pct=28,
    )

    # Clean right-side typography directly on canvas (zero clutter boxes!)
    _add_textbox(
        slide,
        left=6.62,
        top=1.96,
        width=5.90,
        height=0.42,
        text="Research Question #1  ·  ELLIPSE Corpus",
        font_size=16.5,
        bold=False,
        color=CHARCOAL,
    )
    _add_textbox(
        slide,
        left=6.62,
        top=2.52,
        width=6.10,
        height=1.60,
        text="Rubric-Aware\nLLM Essay Scoring",
        font_size=39.0,
        bold=True,
        color=CHARCOAL,
        line_spacing=1.12,
    )
    _add_textbox(
        slide,
        left=6.62,
        top=4.14,
        width=5.90,
        height=0.38,
        text="Pre-Registered Experiment & Forensic Error Audit",
        font_size=14.0,
        color=SLATE,
    )
    _add_rich_line(
        slide,
        left=6.62,
        top=4.84,
        width=5.90,
        height=0.36,
        segments=[("Created By: ", True, BLACK), ("Mohammed Kamal", False, BLACK)],
        font_size=14.0,
    )
    _add_rich_line(
        slide,
        left=6.62,
        top=5.26,
        width=5.90,
        height=0.36,
        segments=[("Challenge: ", True, BLACK), ("CIS-AI-MER-01  ·  December 2026", False, BLACK)],
        font_size=13.5,
    )

    _set_notes(
        slide,
        "Timing: ~0:45.\n"
        "Hello everyone. I am Mohammed Kamal, presenting my submission for CIS-AI-MER-01 on Research Question #1: "
        "Does rubric-aware prompting improve criterion-level LLM essay scoring on the ELLIPSE corpus? "
        "Before touching any LLM, we audited the dataset itself, locked our hypotheses before opening test.csv, "
        "and ran a fully reproducible evaluation ($0 on Gemini 3.5 Flash-Lite, 1,070 cached calls). Let's start "
        "with a quick 5-step outline.",
    )


def build_slide_02(prs: PresentationType) -> None:
    """Slide 2: Clean 5-Step Presentation Outline (ref_70 flow + ref_5 red bottom takeaway)."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 2, "Presentation Outline")

    _add_textbox(
        slide,
        left=0.72,
        top=1.34,
        width=11.9,
        height=0.40,
        text="Five connected steps from auditing the dataset to planning our next experiment:",
        font_size=14.5,
        color=BLACK,
    )

    steps = [
        ("1. Dataset & Audit", "How ELLIPSE was built, filtered, and where bias entered."),
        ("2. Experiment Plan", "Workflow steps, 4 hypotheses, and metric choices."),
        ("3. Main Results", "Rubric gains, the calibration twist, and control checks."),
        ("4. Error Forensics", "Trait halo, causal edits, stability, and hidden biases."),
        ("5. Limits & Next", "Honest limitations and our calibrated next experiment."),
    ]

    card_w = 2.12
    card_h = 2.38
    gap = 0.33
    start_x = 0.72
    top_y = 2.18

    for idx, (hdr, body) in enumerate(steps):
        x = start_x + idx * (card_w + gap)
        is_last = idx == len(steps) - 1
        _add_step_card(
            slide,
            left=x,
            top=top_y,
            width=card_w,
            height=card_h,
            header_text=hdr,
            body_text=body,
            border_color=GREEN if is_last else ROYAL,
            header_fill=GREEN_HDR if is_last else STEP_HDR,
            body_fill=GREEN_BG if is_last else BLUE_BODY,
            header_text_color=GREEN if is_last else ROYAL_DARK,
            header_h=0.48,
            body_font_size=12.4,
        )
        if not is_last:
            ax1 = x + card_w + 0.04
            ax2 = x + card_w + gap - 0.04
            ay = top_y + card_h / 2.0
            _add_curved_arrow(
                slide,
                x1=ax1,
                y1=ay,
                cx1=(ax1 + ax2) / 2.0,
                cy1=ay,
                cx2=(ax1 + ax2) / 2.0,
                cy2=ay,
                x2=ax2,
                y2=ay,
                color=ROYAL,
                pt=2.6,
            )

    # Clean bottom key-question line matching ref_5.png
    _add_rich_line(
        slide,
        left=0.72,
        top=5.32,
        width=11.9,
        height=0.60,
        segments=[
            ("Core Research Question: ", True, BLACK),
            ("Does rubric-aware prompting improve criterion-level LLM scoring on ELLIPSE?", True, RED),
        ],
        font_size=14.8,
    )

    _set_notes(
        slide,
        "Timing: ~0:45.\n"
        "Here is our 5-step story across 10 slides: (1) First, we audit how ELLIPSE was built and where selection "
        "and rater biases entered (Slide 3). (2) Next, we show how those audit findings shaped our experiment steps "
        "and 4 pre-registered hypotheses (Slide 4). (3) Then we unpack H1a/H1b, H2, and H3 one by one (Slides 5–7). "
        "(4) Fourth, we run error forensics: trait halo, causal perturbation, stability, confidence collapse, and "
        "rater/PII biases (Slides 8–9). (5) Finally, we close with honest limitations and our concrete calibrated "
        "next experiment (Slide 10).",
    )


def build_slide_03(prs: PresentationType) -> None:
    """Slide 3: Animated Rounded-Curve ELLIPSE Pipeline & Key Problems (Restyled to Match Template)."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 3, "ELLIPSE Dataset Pipeline & Key Problems")

    # Compact qualitative color legend (zero numeric severity scores!)
    _add_textbox(slide, 1.16, 0.94, 1.40, 0.26, "Legend:", font_size=10.5, bold=True, color=BLACK)
    _add_curved_arrow(slide, 1.92, 1.07, 2.08, 1.00, 2.22, 1.00, 2.38, 1.07, color=AMBER, pt=3.4, arrow_end=False)
    _add_textbox(slide, 2.46, 0.94, 1.40, 0.26, "Moderate Bias", font_size=10.2, bold=True, color=AMBER)
    _add_curved_arrow(slide, 3.92, 1.07, 4.08, 1.00, 4.22, 1.00, 4.40, 1.07, color=RED, pt=6.0, arrow_end=False)
    _add_textbox(slide, 4.48, 0.94, 1.40, 0.26, "High Severity", font_size=10.2, bold=True, color=RED)
    _add_curved_arrow(slide, 5.90, 1.07, 6.06, 1.00, 6.20, 1.00, 6.38, 1.07, color=GREEN, pt=3.0, arrow_end=False)
    _add_textbox(slide, 6.46, 0.94, 1.45, 0.26, "Sealed Eval", font_size=10.2, bold=True, color=GREEN)
    _add_textbox(
        slide,
        9.40,
        0.94,
        3.28,
        0.26,
        text="Animated on click [1]–[4]",
        font_size=10.0,
        italic=True,
        color=SLATE,
        align=PP_ALIGN.RIGHT,
    )

    # Starting Input Nodes (visible immediately on slide entry)
    _add_node_circle(slide, 1.20, 2.36, 1.06, "600k", "US Essays", border_color=ROYAL, border_pt=2.6)
    _add_node_circle(slide, 1.20, 4.24, 1.06, "18P / 38R", "Lit & Rubrics", border_color=ROYAL, border_pt=2.6)

    # --- CLICK 1: Student Essays -> 3 Filters -> 8,890 Candidates (Moderate Bias) ---
    c1: list[Any] = [
        _add_curved_arrow(slide, 1.76, 2.34, 2.32, 2.06, 2.74, 2.06, 3.24, 2.34, color=AMBER, pt=3.6),
        _add_textbox(slide, 1.82, 1.82, 1.38, 0.24, "3 Filters", font_size=10.0, bold=True, color=BLACK, align=PP_ALIGN.CENTER),
        _add_textbox(slide, 1.74, 2.40, 1.54, 0.24, "ELL · Demo · ≥75%", font_size=8.8, bold=True, color=AMBER, align=PP_ALIGN.CENTER),
        _add_step_badge(slide, 2.50, 2.14, "1", fill_color=AMBER, diam=0.28),
        _add_node_circle(slide, 3.80, 2.36, 1.04, "8,890", "Candidates", border_color=AMBER, border_pt=2.8),
    ]
    c1.extend(
        _add_callout_card(
            slide,
            0.65,
            5.52,
            2.86,
            1.36,
            "1",
            "3-Filter Selection",
            "Moderate",
            "Binary ELL + ≥75% spell clips weak essays (1.0–1.5 scarce).",
            AMBER,
            AMBER_BG,
        )
    )

    # --- CLICK 2: 18P/38R -> Selection & Boards -> 7 Scales 1–5 (Moderate Bias) ---
    c2: list[Any] = [
        _add_curved_arrow(slide, 1.76, 4.26, 2.32, 4.54, 2.74, 4.54, 3.24, 4.26, color=AMBER, pt=3.6),
        _add_textbox(slide, 1.74, 3.94, 1.54, 0.24, "Selection & Boards", font_size=9.4, bold=True, color=BLACK, align=PP_ALIGN.CENTER),
        _add_textbox(slide, 1.74, 4.56, 1.54, 0.24, "Grammar vague (34w)", font_size=8.7, bold=True, color=AMBER, align=PP_ALIGN.CENTER),
        _add_step_badge(slide, 2.50, 4.44, "2", fill_color=AMBER, diam=0.28),
        _add_node_circle(slide, 3.80, 4.24, 1.04, "7 Scales", "1–5 Rubric", border_color=AMBER, border_pt=2.8),
    ]
    c2.extend(
        _add_callout_card(
            slide,
            3.71,
            5.52,
            2.86,
            1.36,
            "2",
            "Rubric Selection",
            "Moderate",
            "38 rubrics narrowed to 7 scales; Grammar left vague (34w).",
            AMBER,
            AMBER_BG,
        )
    )

    # --- CLICK 3: Converge -> 8,890 Rated Pool -> MFRM -> -2,408 Dropped (High Severity) ---
    c3: list[Any] = [
        _add_curved_arrow(slide, 4.35, 2.46, 4.92, 2.60, 5.10, 3.04, 5.42, 3.20, color=ROYAL, pt=2.5),
        _add_curved_arrow(slide, 4.35, 4.14, 4.92, 4.00, 5.10, 3.56, 5.42, 3.40, color=ROYAL, pt=2.5),
        _add_node_circle(slide, 5.98, 3.30, 1.06, "8,890", "2 Raters", border_color=RED, border_pt=3.0),
        _add_textbox(slide, 5.42, 3.90, 1.12, 0.24, "κ < 0.60!", font_size=9.6, bold=True, color=RED, align=PP_ALIGN.CENTER),
        _add_curved_arrow(slide, 6.55, 3.30, 6.84, 3.16, 7.06, 3.16, 7.34, 3.30, color=RED, pt=6.0),
        _add_node_circle(slide, 7.94, 3.30, 1.14, "MFRM", "Infit Filter", border_color=RED, border_pt=3.5, title_color=RED),
        _add_curved_arrow(slide, 8.28, 2.75, 8.54, 2.06, 8.88, 1.92, 9.30, 1.94, color=RED, pt=6.4),
        _add_step_badge(slide, 8.64, 2.20, "3", fill_color=RED, diam=0.30),
        _add_node_circle(
            slide,
            9.88,
            1.94,
            1.04,
            "−2,408",
            "27% Cut",
            border_color=RED,
            border_pt=3.2,
            fill_color=RED_BG,
            title_color=RED,
            dashed=True,
        ),
        _add_textbox(
            slide,
            10.48,
            1.68,
            1.56,
            0.52,
            "Cuts 97.7% of\n≥2.0-spread!",
            font_size=9.1,
            bold=True,
            color=RED,
            line_spacing=1.14,
        ),
    ]
    c3.extend(
        _add_callout_card(
            slide,
            6.77,
            5.52,
            2.86,
            1.36,
            "3",
            "Low κ & MFRM Cut",
            "High",
            "All κ < 0.60; MFRM cut 27% — removing 97.7% of ≥2.0 spread.",
            RED,
            RED_BG,
        )
    )

    # --- CLICK 4: Lower Bypass + 6,482 Final -> Train (3,911) & Test (2,571) ---
    c4: list[Any] = [
        _add_curved_arrow(slide, 8.55, 3.34, 8.88, 3.40, 9.08, 3.52, 9.36, 3.60, color=AMBER, pt=3.4),
        _add_textbox(slide, 8.56, 3.08, 0.86, 0.24, "73% kept", font_size=8.8, bold=True, color=SLATE, align=PP_ALIGN.CENTER),
        _add_curved_arrow(slide, 8.06, 3.92, 8.38, 4.96, 9.52, 4.96, 9.86, 4.26, color=RED, pt=6.4),
        _add_step_badge(slide, 8.96, 4.70, "4", fill_color=RED, diam=0.30),
        _add_textbox(
            slide,
            7.36,
            4.90,
            3.20,
            0.26,
            text="13 rater severity levels left unadjusted!",
            font_size=9.1,
            bold=True,
            color=RED,
            align=PP_ALIGN.CENTER,
        ),
        _add_node_circle(slide, 9.96, 3.66, 1.12, "6,482", "Final Corpus", border_color=ROYAL, border_pt=3.0),
        _add_curved_arrow(slide, 10.54, 3.48, 10.98, 3.24, 11.16, 2.86, 11.54, 2.76, color=ROYAL, pt=2.8),
        _add_node_circle(slide, 12.10, 2.72, 1.00, "3,911", "Train", border_color=ROYAL, border_pt=2.6),
        _add_curved_arrow(slide, 10.54, 3.84, 10.98, 4.08, 11.16, 4.44, 11.54, 4.54, color=GREEN, pt=3.0),
        _add_node_circle(
            slide,
            12.10,
            4.56,
            1.00,
            "2,571",
            "Test",
            border_color=GREEN,
            border_pt=3.0,
            fill_color=GREEN_BG,
            title_color=GREEN,
        ),
        _add_textbox(slide, 11.52, 5.10, 1.16, 0.24, "Sealed Eval", font_size=8.9, bold=True, color=GREEN, align=PP_ALIGN.CENTER),
    ]
    c4.extend(
        _add_callout_card(
            slide,
            9.83,
            5.52,
            2.85,
            1.36,
            "4",
            "Unadjusted Raters",
            "High",
            "Raw (R1+R2)/2 kept despite 0.79-pt rater gap (Test p=9.5e-7).",
            RED,
            RED_BG,
        )
    )

    _add_click_fade_animations(
        slide,
        [
            [s.shape_id for s in c1],
            [s.shape_id for s in c2],
            [s.shape_id for s in c3],
            [s.shape_id for s in c4],
        ],
    )

    _set_notes(
        slide,
        "Timing: ~2:00 (4 smooth slide-show clicks).\n"
        "Every audit calculation strictly excluded test.csv (zero data leakage: train_raw = 3,911, non-test raw = 6,316).\n"
        "[Click 1 — Moderate Bias]: From 600k US essays, binary ELL status, demographic stratification, and a >=75% "
        "spelling filter selected 8,890 essays — clipping the bottom tail (scores 1.0–1.5 scarce; mild right-skew "
        "+0.04 to +0.23, motivating stratified sampling).\n"
        "[Click 2 — Moderate Bias]: 18 studies & 38 rubrics were narrowed into 7 analytic 1–5 scales, leaving Grammar "
        "with only 34 vague words (vs. 99–122 words for other traits), which causes the worst >=2-pt clash rate (8.61%).\n"
        "[Click 3 — High Severity]: All 7 pre-adjudication human kappas fall below 0.60 (0.518–0.593). A unidimensional "
        "MFRM Infit filter [0.6, 1.4] then cut 2,408 essays (27%) — deleting 97.7% (169/173) of all >=2.0-spread "
        "essays, including 100%-agreed spiky profiles (e.g., Row 6942: [3,4,3,3,3,2,2]). Thus 90.6% of kept train "
        "essays sit within <=1.0 spread, which directly motivates our synthetic Break Conventions perturbation.\n"
        "[Click 4 — High Severity]: MFRM also detected 13 distinct human rater severity levels (0.79-pt gap from "
        "rater_9 = 2.67 to rater_19 = 3.46), yet the published dataset skipped Fair Average adjustment and released "
        "raw (R1+R2)/2 scores — leaving 3,911 Train and 2,571 sealed Test essays.",
    )


def build_slide_04(prs: PresentationType) -> None:
    """Slide 4: Experiment Steps & Pre-Registered Hypotheses (What We Test & Why — Zero Conditions Table)."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 4, "Experiment Steps & Pre-Registered Hypotheses")

    # Top strip: 4 crisp rounded workflow steps (ref_70 style, cleanly below badge chrome)
    flow_steps = [
        ("1. Seal & Stratify", "Lock test.csv; N=200 (Low/Mid/High)"),
        ("2. Prompt Scoring", "3 prompts at T=0.0 (600 calls)"),
        ("3. Repeat Stability", "n=50, k=3 at T=0.2 (450 calls)"),
        ("4. Audit & Perturb", "Quotes, harshness & edits (n=20)"),
    ]

    step_w = 2.74
    step_h = 1.16
    gap = 0.34
    start_x = 0.68
    top_y = 1.38

    for idx, (hdr, body) in enumerate(flow_steps):
        x = start_x + idx * (step_w + gap)
        is_last = idx == len(flow_steps) - 1
        _add_step_card(
            slide,
            left=x,
            top=top_y,
            width=step_w,
            height=step_h,
            header_text=hdr,
            body_text=body,
            border_color=GREEN if is_last else ROYAL,
            header_fill=GREEN_HDR if is_last else STEP_HDR,
            body_fill=GREEN_BG if is_last else BLUE_BODY,
            header_text_color=GREEN if is_last else ROYAL_DARK,
            header_h=0.38,
            body_font_size=11.4,
        )
        if not is_last:
            ax1 = x + step_w + 0.04
            ax2 = x + step_w + gap - 0.04
            ay = top_y + step_h / 2.0
            _add_curved_arrow(
                slide,
                x1=ax1,
                y1=ay,
                cx1=(ax1 + ax2) / 2.0,
                cy1=ay,
                cx2=(ax1 + ax2) / 2.0,
                cy2=ay,
                x2=ax2,
                y2=ay,
                color=ROYAL,
                pt=2.5,
            )

    # Middle section: Clean 4-row Hypotheses Table (What We Test & Why from Audit — ref_5 style!)
    _add_textbox(
        slide,
        left=0.68,
        top=2.76,
        width=11.96,
        height=0.32,
        text="Pre-Registered Hypotheses — What We Test & Why (From Dataset Audit):",
        font_size=13.5,
        bold=True,
        color=BLACK,
    )

    hyp_rows = [
        ("H1a", "Full Rubric > Names-Only", "Test if descriptors beat bare names (length alone ≈ 0 QWK)."),
        ("H1b", "Full Rubric > Shuffled", "Exact token match (1,567) rules out prompt-length gains."),
        ("H2", "Detailed Traits > Grammar", "Audit found Grammar has only 34 vague words (vs. 99–122w)."),
        ("H3", "Shuffled tracks swapped trait", "Check if LLM reads rubric text vs. defaulting to trait names."),
    ]
    _add_clean_table(
        slide,
        left=0.68,
        top=3.14,
        width=11.96,
        col_widths=(1.20, 3.66, 7.10),
        headers=("ID", "What We Test", "Why We Test It (From Audit)"),
        rows=hyp_rows,
        font_size=12.4,
        header_height=0.46,
        row_height=0.64,
        aligns=(PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT),
    )

    # Bottom justification takeaway line (ref_5 / ref_7 signature style!)
    _add_rich_line(
        slide,
        left=0.68,
        top=6.42,
        width=11.96,
        height=0.45,
        segments=[
            ("Key Choices: ", True, BLACK),
            (
                "QWK + MAE + r avoids the MAE trap (const 3.0 beats humans on 2 traits); "
                "N=200 gives CI < ±0.10; n=50, k=3 meets Koo & Li (2016).",
                True,
                RED,
            ),
        ],
        font_size=12.1,
    )

    _set_notes(
        slide,
        "Timing: ~2:00.\n"
        "Every choice in this experiment is driven directly by the Slide 3 audit and locked in PREREGISTRATION.md "
        "before opening test.csv:\n"
        "• Step 1 (Seal & Stratify): Because train.csv is mildly right-skewed (+0.04..+0.23) with sparse 1.0–1.5 "
        "scores, we stratify into Low/Mid/High on N=200 (train-only 400-resample bootstrap shows N=200 is the first "
        "size where single-trait 95% QWK CI drops below ±0.10 [±0.099] and expected coverage of the 15.6x-skewed "
        "44 prompts crosses 90% [41.0/44 expected; 39/44 realized]).\n"
        "• Why QWK + MAE + Pearson r? Predicting constant 3.0 gives QWK=0.000 yet beats human-vs-human |R1-R2| MAE "
        "on Cohesion (0.521 < 0.538) and Syntax (0.486 < 0.493). Meanwhile, Grammar has the highest raw QWK (0.460) "
        "only because wider variance inflates QWK's denominator 1.39x despite the worst >=2-pt clash rate (8.61%). "
        "Reporting QWK + MAE + r together prevents either metric from fooling us.\n"
        "• Why Word-Count Ridge (0.004) & TF-IDF Ridge (0.360) baselines? Unlike ASAP-AES, ELLIPSE length alone "
        "predicts nothing (QWK = 0.004), so LLM gains must come from writing quality.\n"
        "• Why n=50, k=3 separate stability runs (450 calls at T=0.2) instead of trusting model confidence? "
        "First, Koo & Li (2016) require n>=30 and k>=3 for valid ICC(2,1) (giving 300 SD estimates & 900 pairwise "
        "checks without mixing T=0.0 and T=0.2). Second, we found verbalized LLM confidence collapses to 0.90 on "
        "91.0% of Full and 99.7% of Shuffled scores — proving empirical k=3 stability is essential.\n"
        "• Hypotheses H1a–H3: H1a tests rubric value; H1b controls exact token length (1,567 tokens via Shuffled "
        "descriptors); H2 tests if well-specified traits (99–122w) gain more than vague Grammar (34w); H3 tests "
        "whether Shuffled shifts correlation toward the swapped source criterion.",
    )


def build_slide_05(prs: PresentationType) -> None:
    """Slide 5: H1a & H1b — Rubric Value vs. The Calibration Twist (Grounded in Slide 3 Audit)."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 5, "H1a & H1b: Rubric Value vs. The Calibration Twist")

    # Crisp full-width Recharts figure (Panel A: Per-criterion QWK + Panel B: Harshness Confound)
    _add_figure_card(
        slide,
        img_path=FIG_DIR / "fig1_main_comparison.png",
        left=0.68,
        top=1.28,
        width=11.96,
        height=3.78,
        pad_in=0.10,
    )

    # Two concise side-by-side verdict cards
    _add_verdict_card(
        slide,
        left=0.68,
        top=5.20,
        width=5.82,
        height=1.12,
        header_text="H1a SUPPORTED — Official Rubric Beats Bare Names",
        body_text=(
            "Full (0.345) > Names-Only (0.260): +0.085 QWK across 6/6 traits "
            "(p = 1.1e-22, r_rb = -0.87; Word-Count floor = 0.004)."
        ),
        accent=GREEN,
        bg_color=GREEN_BG,
    )
    _add_verdict_card(
        slide,
        left=6.82,
        top=5.20,
        width=5.82,
        height=1.12,
        header_text="H1b FALSIFIED — Calibration Artifact, Not Better Grading",
        body_text=(
            "Shuffled (0.402) > Full (0.345) on raw QWK, yet Full ranks #1 "
            "(r = 0.632 vs 0.609) & hits 0.588 aligned (> Human 0.511)!"
        ),
        accent=RED,
        bg_color=RED_BG,
    )

    # Bottom 1-line Red Audit Link
    _add_rich_line(
        slide,
        left=0.68,
        top=6.48,
        width=11.96,
        height=0.44,
        segments=[
            ("Why Logical (Audit Link): ", True, BLACK),
            (
                "MFRM kept 90.6% of essays within ≤1.0 spread (Halo r=0.65), so Shuffled's milder hedging (-0.58) lifts raw QWK.",
                True,
                RED,
            ),
        ],
        font_size=11.9,
    )

    _set_notes(
        slide,
        "Timing: ~2:15.\n"
        "Here are our first two pre-registered hypotheses on the locked N=200 test subset:\n"
        "• H1a (SUPPORTED): Providing the official ELLIPSE rubric raises Macro QWK from 0.260 (Names-Only) to 0.345 "
        "(+0.085, 95% CI [+0.062, +0.107], Wilcoxon p = 1.13e-22, r_rb = -0.871), winning on all 6/6 criteria "
        "(Holm-adjusted p < 6e-11 on every trait) and cutting MAE from 0.924 to 0.745. Remember Word-Count Ridge "
        "scores just 0.004 QWK, so this gain reflects real writing cues.\n"
        "• H1b (FALSIFIED on raw QWK — The Calibration Twist!): Surprisingly, Shuffled (same 1,567 tokens, scrambled "
        "rubrics) beats Full on raw QWK (0.402 vs 0.345, p = 7.9e-14). Is that logical? YES — Panel B exposes the "
        "exact mechanism! All three zero-shot prompts are systematically harsh (Full = -0.715, Names = -0.912, "
        "Shuffled = -0.578; 0% of LLM scores ever reach 4.5–5.0). When rubrics contradict trait names in Shuffled, "
        "the model hedges toward the middle (-0.58 instead of -0.72), which mechanically lowers squared penalty in QWK!\n"
        "• Proof & Audit Link: On bias-free ranking (Pearson r), Full is #1 (0.632 > Names 0.626 > Shuffled 0.609). "
        "Once we remove the constant mean offset (exploratory mean-aligned QWK), Full jumps from 0.345 to 0.588 "
        "(MAE 0.745 -> 0.391), beating both TF-IDF (0.360) and the dual-human ceiling (0.511; Paper Kappa 0.562). "
        "Why didn't Shuffled completely crash? Directly because Slide 3's MFRM filter cut 97.7% of >=2.0-spread "
        "essays (leaving 90.6% within <=1.0 spread; Human Halo r = 0.65), so mismatched descriptors still land near "
        "the essay's overall proficiency band.",
    )


def build_slide_06(prs: PresentationType) -> None:
    """Slide 6: H2 — Detailed Rubrics Outperform Vague Grammar (Resolves Audit Grammar Paradox)."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 6, "H2: Detailed Rubrics Outperform Vague Grammar")

    # Left side: Verdict pill + 4 crisp Arial bullets (ref_7 style)
    _add_status_pill(
        slide,
        left=0.68,
        top=1.34,
        width=5.10,
        height=0.40,
        text="H2 SUPPORTED  ·  Δdiff = +0.033 (95% CI > 0)",
        fill_color=GREEN_BG,
        border_color=GREEN,
        text_color=GREEN,
        font_size=11.6,
    )

    _add_bullets(
        slide,
        left=0.68,
        top=1.94,
        width=5.42,
        height=4.10,
        items=[
            (
                "Result:",
                "Detailed traits (99–122w) gain +0.097 ΔQWK vs. +0.064 for Grammar (34w). "
                "Cohesion (121w) surges +0.156 to 0.509 (≈ human 0.521).",
            ),
            (
                "Audit Link (Grammar Paradox):",
                "Slide 3 showed Grammar's 34 vague words caused the worst human ≥2-pt clash (8.61%; "
                "high Paper κ was a 1.39× variance artifact).",
            ),
            (
                "Stability Echo:",
                "Vague Grammar also has lower LLM consistency (ICC = 0.815, 54% exact match vs. Cohesion 0.944).",
            ),
            (
                "Nuance (Phraseology):",
                "104w gained +0.050 raw due to -0.89 harshness, yet reaches 0.585 once mean-aligned.",
            ),
        ],
        font_size=12.4,
        space_after=11.0,
    )

    # Right side: Crisp cropped Panel A of fig2_h2_h3_mechanisms.png
    _add_figure_card(
        slide,
        img_path=FIG_DIR / "fig2_h2_h3_mechanisms.png",
        left=6.32,
        top=1.28,
        width=6.32,
        height=4.74,
        crop_x=(0, 1486),
        pad_in=0.14,
    )

    # Bottom 1-line Red Verdict
    _add_rich_line(
        slide,
        left=0.68,
        top=6.36,
        width=11.96,
        height=0.48,
        segments=[
            ("Logical Verdict: ", True, BLACK),
            (
                "Concrete anchors (e.g., Cohesion transitions) boost both humans and LLMs — vague 34-word rubrics fail both.",
                True,
                RED,
            ),
        ],
        font_size=12.8,
    )

    _set_notes(
        slide,
        "Timing: ~1:45.\n"
        "H2 directly tests a prediction we formed during the Slide 3 Dataset Audit before ever touching test.csv:\n"
        "• Result (SUPPORTED): The four richly specified criteria (99–122 words: Vocabulary 122w, Cohesion 121w, "
        "Phraseology 104w, Syntax 99w) averaged +0.097 ΔQWK (95% CI [+0.071, +0.122]) over Names-Only, compared to "
        "just +0.064 ([+0.032, +0.096]) for vague Grammar (34 words). The paired bootstrap interaction difference is "
        "+0.033 (95% CI [+0.0001, +0.065] — strictly above zero!).\n"
        "• Standout proof: Cohesion (121 words, full of concrete transition & paragraph anchors) jumped +0.156 QWK "
        "(0.353 -> 0.509), essentially matching the human ceiling (0.521) even WITHOUT calibration!\n"
        "• Audit Link (Resolving the Grammar Paradox): In Notebook 01, Grammar looked deceptive — it had the highest "
        "Paper Kappa (0.593) purely because its wider variance inflated QWK's chance denominator 1.39x, while actually "
        "suffering the WORST human >=2-pt clash rate (8.61%). Here we see the exact same flaw hit the LLM: a 34-word "
        "rubric gives neither humans nor LLMs clear scoring boundaries (Grammar stability ICC = 0.815 and only 54% "
        "3-run exact match, vs. Cohesion ICC = 0.944).\n"
        "• Important Nuance: Why did Phraseology (104w) gain only +0.050 raw? Because Phraseology had the single "
        "harshest LLM bias (-0.885); after mean alignment its Cal-QWK hits 0.585. So word count alone isn't magic — "
        "observable, concrete decision anchors are what matter.",
    )


def build_slide_07(prs: PresentationType) -> None:
    """Slide 7: H3 — Mechanistic Test: Does the LLM Read Rubric Text or Follow Trait Names?"""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 7, "H3: Does the LLM Actually Read the Rubric Text?")

    # Left side: Crisp cropped Panel B of fig2_h2_h3_mechanisms.png (alternates layout from Slide 6!)
    _add_figure_card(
        slide,
        img_path=FIG_DIR / "fig2_h2_h3_mechanisms.png",
        left=0.68,
        top=1.28,
        width=6.04,
        height=4.74,
        crop_x=(1486, 2984),
        pad_in=0.14,
    )

    # Right side: Verdict pill + 4 crisp Arial bullets
    _add_status_pill(
        slide,
        left=7.00,
        top=1.34,
        width=5.40,
        height=0.40,
        text="H3 SUPPORTED (Directional)  ·  Mixed Mechanism",
        fill_color=AMBER_BG,
        border_color=AMBER,
        text_color=AMBER,
        font_size=11.4,
    )

    _add_bullets(
        slide,
        left=7.00,
        top=1.94,
        width=5.64,
        height=4.10,
        items=[
            (
                "Own-Trait Drop (6/6):",
                "Mismatched rubrics hurt own-label ranking on every trait (Macro Δr_own = -0.023; "
                "Vocab -0.050, Grammar -0.047).",
            ),
            (
                "Source Shift (+0.011):",
                "Modest positive macro shift (CI [-0.026, +0.048]), led by a significant jump on "
                "Conventions ← Phraseology (+0.076, CI > 0).",
            ),
            (
                "Audit Link (Why Modest?):",
                "MFRM left 90.6% of essays within ≤1.0 spread (Halo r=0.65), masking swaps across "
                "correlated traits — except Mechanics vs. Phraseology.",
            ),
            (
                "Mechanism:",
                "The LLM blends rubric text + trait-name prior (neither blind obedience nor ignoring).",
            ),
        ],
        font_size=12.3,
        space_after=10.5,
    )

    # Bottom 1-line Red Bridge to Error Forensics (Slide 8)
    _add_rich_line(
        slide,
        left=0.68,
        top=6.36,
        width=11.96,
        height=0.48,
        segments=[
            ("Why Next Slide Matters: ", True, BLACK),
            (
                "Correlated natural essays hide trait isolation — next we test Halo/MTMM & causal Conventions edits.",
                True,
                RED,
            ),
        ],
        font_size=12.8,
    )

    _set_notes(
        slide,
        "Timing: ~1:45.\n"
        "H3 asks the deepest mechanistic question: when we scramble the rubric descriptors across criteria in "
        "Shuffled, does the LLM actually follow the swapped rubric text or ignore it and rely on its pretrained "
        "understanding of the trait name?\n"
        "• Result (Directionally SUPPORTED, Mixed Mechanism): Looking at Panel B, scrambling the rubric hurt "
        "correlation with the essay's OWN true criterion on all 6/6 traits (grey bars all negative; Macro Δr_own = "
        "-0.023, largest drops on Vocabulary -0.050 and Grammar -0.047). Meanwhile, correlation with the SWAPPED "
        "source trait shifted modestly positive overall (Macro Δr_src = +0.011, 95% CI [-0.026, +0.048] — honest "
        "reporting: CI crosses zero macro-wide), driven by a statistically significant jump on Conventions ← Phraseology "
        "(+0.076, 95% CI [+0.004, +0.147])!\n"
        "• Why is this result 100% logical — and tied to Slide 3's Audit? Two reasons:\n"
        "  1. Because MFRM deleted 97.7% of >=2.0-spread essays (90.6% of ELLIPSE essays sit within <=1.0 spread; "
        "Human Halo r = 0.65), correlated language traits like Syntax/Vocabulary or Phraseology/Grammar share almost "
        "the same human rank order — so swapping them leaves very little orthogonal signal to measure. Only when we "
        "cross a truly distinct boundary — spelling/punctuation Mechanics (Conventions) receiving Lexical Phraseology "
        "descriptors — does the source shift pop out cleanly (+0.076)!\n"
        "  2. The LLM combines BOTH signals: its pretrained trait-name prior AND the rubric text.\n"
        "• Transition to Slide 8: Because natural ELLIPSE essays are too halo-compressed to cleanly prove trait "
        "isolation observationally, we next check the full Halo/MTMM matrix AND run a synthetic causal perturbation "
        "(Break Conventions) to isolate one trait directly.",
    )


def build_slide_08(prs: PresentationType) -> None:
    """Slide 8: Error Forensics I — Trait Halo, MTMM Validity & Causal Perturbation."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 8, "Error Forensics I: Trait Halo & Causal Perturbation")

    # Crisp full-width 3-panel Halo & MTMM heatmap card
    _add_figure_card(
        slide,
        img_path=FIG_DIR / "fig3_halo_mtmm.png",
        left=0.68,
        top=1.28,
        width=11.96,
        height=3.74,
        pad_in=0.10,
    )

    # Two clean side-by-side cards: Observational Halo/MTMM vs. Causal Proof
    _add_verdict_card(
        slide,
        left=0.68,
        top=5.16,
        width=5.82,
        height=1.16,
        header_text="Observational Coupling — Halo Amplified, MTMM 3/6",
        body_text=(
            "LLM shrinks within-essay spread (0.89 → 0.67; 99% ≤ 1.0) & raises Halo "
            "(0.65 → 0.80), yet Full beats Names/Shuffled on MTMM (3/6 vs 2/6; Conv p < 0.05)."
        ),
        accent=ROYAL_DARK,
        bg_color=BLUE_BODY,
    )
    _add_verdict_card(
        slide,
        left=6.82,
        top=5.16,
        width=5.82,
        height=1.16,
        header_text="Causal Proof — Break Conventions (n = 20, Full Rubric)",
        body_text=(
            "Stripping punctuation & caps drops Conventions by -1.025 (85% dropped) vs "
            "0.305 spillover → 3.36× target selectivity (p = 3.6e-4, r_rb = +0.91)."
        ),
        accent=GREEN,
        bg_color=GREEN_BG,
    )

    # Bottom 1-line Red Verdict linking back to MFRM spread cut
    _add_rich_line(
        slide,
        left=0.68,
        top=6.48,
        width=11.96,
        height=0.44,
        segments=[
            ("Audit Link: ", True, BLACK),
            (
                "MFRM cut 97.7% of ≥2.0-spread essays; synthetic edits prove 3.36× trait focus (spillover mostly logical on Syntax -0.43).",
                True,
                RED,
            ),
        ],
        font_size=11.9,
    )

    _set_notes(
        slide,
        "Timing: ~2:00.\n"
        "Slide 7 left us with a sharp question: because ELLIPSE essays are heavily compressed, can the LLM actually "
        "separate individual writing criteria, or is it just assigning one holistic score six times?\n"
        "• Panels A & B (Halo Amplification): Even human ELLIPSE scores have strong inter-trait coupling (mean "
        "off-diagonal r = 0.65; mean within-essay spread 0.89, 88% <= 1.0). The zero-shot LLM amplifies this halo "
        "to r = 0.80 and shrinks spread to 0.67 (99% <= 1.0), with especially tight coupling (0.84–0.89) among "
        "Cohesion, Syntax, Phraseology, and Grammar.\n"
        "• Panel C (MTMM Discriminant Validity): Despite that halo, Full Rubric improves MTMM diagonal dominance "
        "to 3/6 traits (Cohesion, Vocabulary, Conventions) vs. only 2/6 for Names-Only and Shuffled — with "
        "Conventions achieving statistically significant discriminant validity (0.630 diagonal vs 0.542 max "
        "off-diagonal, 95% CI [+0.007, +0.174]).\n"
        "• Causal Perturbation (Break Conventions, n=20): Remember Slide 3 showed MFRM deleted 97.7% (169/173) of "
        "natural >=2.0-spread essays, so observational data alone cannot cleanly test trait isolation. We therefore "
        "stripped all punctuation and capitalization on 20 stratified test essays (keeping every word identical). "
        "Conventions plunged -1.025 (2.300 -> 1.275, 85% of essays dropped) vs. only 0.305 mean |Delta| on the "
        "other five criteria — a 3.36x target selectivity (paired Wilcoxon p = 3.60e-4, r_rb = +0.910)! Spillover "
        "concentrated logically on Syntax (-0.425, lost sentence boundaries) with only mild leakage (-0.18 to -0.25) "
        "into untouched lexical traits.",
    )


def build_slide_09(prs: PresentationType) -> None:
    """Slide 9: Error Forensics II — Why Harsh? Stability, Confidence Collapse & Hidden Biases."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 9, "Error Forensics II: Harshness, Stability & Hidden Biases")

    # Left side: 4 high-signal diagnostic bullets directly on canvas (ref_7 style)
    _add_bullets(
        slide,
        left=0.68,
        top=1.34,
        width=5.72,
        height=4.74,
        items=[
            (
                "Why Harsh (-0.72)? Not Hallucination:",
                "88.9% exact quotes (6/6 on worst MAE=1.67 essays cite real errors). "
                "LLM uses native bar vs. ELL curve (0% ≥ 4.5).",
            ),
            (
                "Confidence Collapse → Empirical k=3:",
                "Verbalized confidence collapsed to 0.90 (91% Full, 99.7% Shuffled). "
                "k=3 runs prove Full is most stable (ICC = 0.874).",
            ),
            (
                "Held-Out MFRM Proof (Audit Link):",
                "Train-only human rater harshness predicts test residuals "
                "(ρ = +0.338, p = 9.5e-7), confirming Slide 3's noise.",
            ),
            (
                "Bias Audits (Length vs. PII):",
                "Zero length bias (ρ = -0.044, p = 0.54), yet PII tags (n=23) "
                "penalize Conventions by -0.21 (p = 0.042).",
            ),
        ],
        font_size=12.4,
        space_after=12.0,
    )

    # Right side: Crisp cropped Panel B of fig5_stability_and_calibration.png (Score Shift & 4.0 Ceiling!)
    _add_figure_card(
        slide,
        img_path=FIG_DIR / "fig5_stability_and_calibration.png",
        left=6.62,
        top=1.28,
        width=6.02,
        height=4.76,
        crop_x=(1526, 3030),
        pad_in=0.14,
    )

    # Bottom 1-line Red Root-Cause Takeaway
    _add_rich_line(
        slide,
        left=0.68,
        top=6.36,
        width=11.96,
        height=0.48,
        segments=[
            ("Root Cause: ", True, BLACK),
            (
                "The LLM detects real writing errors faithfully — it simply lacks ELLIPSE's Grade 8–12 developmental scale anchor.",
                True,
                RED,
            ),
        ],
        font_size=12.6,
    )

    _set_notes(
        slide,
        "Timing: ~2:15.\n"
        "This slide brings together four forensic audits that explain WHY errors happen — and closes the loop on "
        "every single issue we spotted back on Slide 3:\n"
        "• 1. Why is the LLM -0.72 harsher (and 0% >= 4.5, shown in the pink ceiling zone on the right)? Manual "
        "inspection of the two largest-error essays (MAE = 1.67: 2652194CF346 and 876A94E72E62) proves the LLM is "
        "NOT hallucinating: 6/6 quotes are exact verbatim spans citing genuine grammar/spelling errors ('we have an "
        "way', 'if their give me homework... sisther'), yet humans awarded 5.0 and 3.5! Across all 1,200 quotes, "
        "88.9% are exact substrings (90.8% whitespace-normalized). The gap is purely a standard mismatch: literal "
        "native-English grading vs. ELLIPSE's lenient Grade 8–12 ELL curve (error grows from -0.31 Low to -0.95 High).\n"
        "• 2. Verbalized Confidence Collapse -> Empirical k=3 Stability: The challenge asked for a confidence output; "
        "we audited it and found it collapsed to 0.90 on 91.0% of Full scores (SD=0.015) and 99.7% (1,196/1,200, "
        "SD=0.003) of Shuffled scores even when rubrics were scrambled! That proves verbalized confidence is "
        "uninformative and justifies our empirical k=3 reliability test (n=50, T=0.2), where Full is strictly the "
        "most stable condition (ICC = 0.874, SD = 0.101, 99.8% within ±0.5 vs. Shuffled ICC = 0.844).\n"
        "• 3. Held-Out MFRM Rater-Harshness Proof: Computing each human rater's harshness strictly on train.csv "
        "predicts sealed test residuals (LLM - Human) at Spearman rho = +0.338 (p = 9.54e-7; Names +0.391, Shuffled "
        "+0.295). Slide 3's unadjusted rater bypass visibly inflates apparent LLM error on held-out essays.\n"
        "• 4. Length vs. PII Bias: Unlike general LLM judges, there is zero verbosity bias (rho = -0.044, p = 0.54). "
        "However, essays containing anonymization tags like GENERIC_NAME (n=23) receive an extra -0.21 penalty on "
        "Conventions (p = 0.042; Vocabulary unaffected p = 0.56) despite System Rule #5 explicitly forbidding it.",
    )


def build_slide_10(prs: PresentationType) -> None:
    """Slide 10: Honest Limitations & Concrete Calibrated Next Experiment (Zero Live Demo)."""
    slide = _new_slide(prs)
    _add_slide_chrome(slide, 10, "Limitations & Concrete Next Experiment")

    # Left Card: Honest Limitations (Amber-accented ref_70 style rounded container)
    _add_round_rect(
        slide,
        left=0.68,
        top=1.40,
        width=5.76,
        height=4.34,
        fill_color=AMBER_BG,
        line_color=AMBER,
        line_pt=1.5,
        radius=0.06,
    )
    hdr_l = _add_round_rect(
        slide,
        left=0.76,
        top=1.48,
        width=5.60,
        height=0.46,
        fill_color=RGBColor(0xFD, 0xE6, 0xC4),
        line_color=None,
        radius=0.16,
    )
    tf_hl = hdr_l.text_frame
    tf_hl.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_hl = tf_hl.paragraphs[0]
    p_hl.alignment = PP_ALIGN.CENTER
    r_hl = p_hl.add_run()
    r_hl.text = "Key Study Limitations"
    r_hl.font.name = FONT_MAIN
    r_hl.font.size = Pt(13.5)
    r_hl.font.bold = True
    r_hl.font.color.rgb = AMBER

    _add_bullets(
        slide,
        left=0.88,
        top=2.12,
        width=5.36,
        height=3.48,
        items=[
            ("Subset Size (N = 200 / 2,571):", "7.8% test split yields ±0.05 macro CIs (39/44 prompts)."),
            ("Single Model:", "Harshness (-0.72) on gemini-3.5-flash-lite may differ on other LLMs."),
            ("Data Exposure:", "test.csv stayed locked, but train.csv (60%) was on Kaggle (2022)."),
            ("External Validity:", "U.S. Grade 8–12 ELLs only; spiky profiles pruned by MFRM."),
        ],
        font_size=12.4,
        space_after=14.0,
        bullet_color=AMBER,
    )

    # Right Card: Concrete Next Experiment (Green-accented ref_70 style rounded container)
    _add_round_rect(
        slide,
        left=6.88,
        top=1.40,
        width=5.76,
        height=4.34,
        fill_color=GREEN_BG,
        line_color=GREEN,
        line_pt=1.5,
        radius=0.06,
    )
    hdr_r = _add_round_rect(
        slide,
        left=6.96,
        top=1.48,
        width=5.60,
        height=0.46,
        fill_color=GREEN_HDR,
        line_color=None,
        radius=0.16,
    )
    tf_hr = hdr_r.text_frame
    tf_hr.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_hr = tf_hr.paragraphs[0]
    p_hr.alignment = PP_ALIGN.CENTER
    r_hr = p_hr.add_run()
    r_hr.text = "Next Experiment: 2×2 Calibrated Factorial"
    r_hr.font.name = FONT_MAIN
    r_hr.font.size = Pt(13.5)
    r_hr.font.bold = True
    r_hr.font.color.rgb = GREEN

    _add_bullets(
        slide,
        left=7.08,
        top=2.12,
        width=5.36,
        height=3.48,
        items=[
            ("2×2 Design:", "Prompt (Full vs Shuffled) × Calibration (Zero-shot vs 3-shot train anchors: 1.5, 3.0, 4.5)."),
            ("Calibration & PII Fix:", "Train-fit affine shift + strip PII tags pre-scoring (fixes -0.21 penalty)."),
            ("Replication:", "Repeat on an open-weight LLM (Qwen / Llama) to test generality."),
            ("Prediction:", "Removes -0.72 harshness, flips Full > Shuffled (~0.58+ QWK), keeps ICC 0.874."),
        ],
        font_size=12.4,
        space_after=13.0,
        bullet_color=GREEN,
    )

    # Bottom 1-line Red Final Takeaway
    _add_rich_line(
        slide,
        left=0.68,
        top=6.12,
        width=11.96,
        height=0.48,
        segments=[
            ("Final Takeaway: ", True, BLACK),
            (
                "Rubric prompting improves ranking, stability & isolation — scale calibration is the missing piece (100% reproducible).",
                True,
                RED,
            ),
        ],
        font_size=12.4,
    )

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "To wrap up honestly and constructively:\n"
        "• Limitations: (1) Our stratified N=200 test subset covers 7.8% of test.csv (39/44 prompts), giving ±0.05 "
        "macro CIs; (2) harshness magnitude may differ across model families beyond gemini-3.5-flash-lite; (3) while "
        "test.csv remained password-encrypted, train.csv appeared on Kaggle in 2022; and (4) ELLIPSE reflects U.S. "
        "Grade 8–12 ELLs with spiky profiles pruned by MFRM.\n"
        "• Concrete Next Experiment (RQ #2): Because exploratory scalar alignment lifted Full Rubric from 0.345 to "
        "0.588 (above the 0.511 human ceiling and 0.562 Paper Kappa), the single highest-value follow-up is a 2x2 "
        "factorial crossing Prompting (Full vs. Shuffled) x Calibration (Zero-shot vs. 3-shot stratified train.csv "
        "anchor essays at bands 1.5, 3.0, 4.5 + train-fit affine shift), replicated on an open-weight model (Qwen/"
        "Llama) with PII-tag preprocessing to eliminate the -0.21 Conventions penalty. Prediction: calibration removes "
        "the -0.72 native-vs-ELL harshness gap, flips Full > Shuffled on raw QWK, and retains Full's top stability "
        "(ICC = 0.874) and 3.36x causal selectivity.\n"
        "• Reproducibility: Every number and chart reproduces offline in ~11 seconds via `uv run python reproduce.py` "
        "(and `--verify-live 2` confirmed 100.0% live-vs-cache exact match). Thank you — happy to take questions!",
    )


# --- Character Count Audit & Entrypoint ---


def _slide_visible_chars(slide: Any) -> int:
    """Count all visible text characters across text frames and table cells on a slide."""
    total = 0
    for shape in slide.shapes:
        if shape.has_text_frame:
            total += len(shape.text_frame.text.strip())
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    total += len(cell.text.strip())
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the ELLIPSE presentation deck.")
    parser.add_argument("--out", type=Path, default=OUT_PPTX, help="Output .pptx path")
    args = parser.parse_args()
    out_path: Path = args.out

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    build_slide_01(prs)
    build_slide_02(prs)
    build_slide_03(prs)
    build_slide_04(prs)
    build_slide_05(prs)
    build_slide_06(prs)
    build_slide_07(prs)
    build_slide_08(prs)
    build_slide_09(prs)
    build_slide_10(prs)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))

    print(f"Built {len(prs.slides)}-slide draft deck -> {out_path}")
    for idx, slide in enumerate(prs.slides, start=1):
        chars = _slide_visible_chars(slide)
        status = "OK" if chars < MAX_CHARS_PER_SLIDE else "OVER LIMIT"
        print(f"  Slide {idx}: {chars:4d} visible chars  [{status} < {MAX_CHARS_PER_SLIDE}]")
        if chars >= MAX_CHARS_PER_SLIDE:
            raise ValueError(f"Slide {idx} exceeded {MAX_CHARS_PER_SLIDE} visible characters ({chars})")


if __name__ == "__main__":
    main()
