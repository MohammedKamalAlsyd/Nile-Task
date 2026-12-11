"""Build the 10-slide story-driven, low-text light-mode presentation (`slides/presentation.pptx`).

Narrative & design principles:
  - Connected 5-stage research story: 1 Audit -> 2 Design -> 3 Test -> 4 Forensics -> 5 Next
  - Slide 2 introduces the full Investigation Keymap (what each stage extracted & why it drove the next)
  - Slides 3-10 display a live stage breadcrumb and causal bridge so every slide connects cleanly
  - Strictly low-text, scannable slides (big metrics, charts, concise fragments) + full Speaker Notes
  - Pure light canvas (#FFFFFF), flat hairlines (zero drop shadows, zero emojis, zero AI card clutter)

Usage:
  uv run python slides/build_slides.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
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

# --- Calm Light-Mode Palette ---
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TINT_BG = RGBColor(0xF6, 0xF8, 0xFB)
WARM_BG = RGBColor(0xFC, 0xF9, 0xF2)
ROW_ALT = RGBColor(0xF8, 0xFA, 0xFC)
ROW_HI = RGBColor(0xEB, 0xF3, 0xFB)

INK = RGBColor(0x1E, 0x24, 0x2B)
MUTED = RGBColor(0x5B, 0x66, 0x73)
FAINT = RGBColor(0x9C, 0xA6, 0xB2)
RULE = RGBColor(0xDA, 0xE2, 0xEA)
NAVY = RGBColor(0x14, 0x3E, 0x6B)
NAVY_SOFT = RGBColor(0x2B, 0x61, 0x99)
GREEN = RGBColor(0x16, 0x65, 0x34)
GREEN_BG = RGBColor(0xF0, 0xFD, 0xF4)
AMBER = RGBColor(0xB4, 0x53, 0x09)
WARM_BORDER = RGBColor(0xE0, 0xC8, 0x91)

# Severity-coded red/amber spectrum (stroke thickness encodes severity)
SEV_LOW = RGBColor(0xD9, 0x77, 0x06)
SEV_MED = RGBColor(0xEA, 0x58, 0x0C)
SEV_CRIT = RGBColor(0xDC, 0x26, 0x26)
MED_BG = RGBColor(0xFF, 0xF7, 0xED)
CRIT_BG = RGBColor(0xFE, 0xF2, 0xF2)

FONT_SERIF = "Georgia"
FONT_SANS = "Segoe UI"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
TOTAL_SLIDES = 10

STAGES = ("1 Audit", "2 Design", "3 Test", "4 Forensics", "5 Next")


# --- Flat Swiss minimalist helpers ---


def _strip_shadow(shape) -> None:
    shape.shadow.inherit = False
    spPr = shape._element.spPr
    effectLst = spPr.find(qn("a:effectLst"))
    if effectLst is not None:
        spPr.remove(effectLst)
    spPr.append(OxmlElement("a:effectLst"))


def _new_slide(prs: PresentationType):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = WHITE
    return slide


def _set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def _add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor,
    line_color: RGBColor | None = None,
    line_pt: float = 0.75,
):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    _strip_shadow(shape)
    return shape


def _add_line(
    slide,
    left: float,
    top: float,
    width: float,
    height: float = 0.014,
    color: RGBColor = RULE,
):
    return _add_rect(slide, left, top, width, height, fill_color=color)


def _add_node_circle(
    slide,
    cx: float,
    cy: float,
    diam: float,
    title: str,
    subtitle: str = "",
    border_color: RGBColor = NAVY,
    border_pt: float = 2.6,
    fill_color: RGBColor = WHITE,
    title_color: RGBColor = INK,
    dashed: bool = False,
):
    """Draw a clean flat circular graph node centered at (cx, cy)."""
    shape = slide.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(cx - diam / 2.0),
        Inches(cy - diam / 2.0),
        Inches(diam),
        Inches(diam),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.color.rgb = border_color
    shape.line.width = Pt(border_pt)
    if dashed:
        ln = shape.line._get_or_add_ln()
        prst_dash = OxmlElement("a:prstDash")
        prst_dash.set("val", "dash")
        ln.append(prst_dash)
    _strip_shadow(shape)

    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    p1.line_spacing = 1.05
    r1 = p1.add_run()
    r1.text = title
    r1.font.name = FONT_SANS
    r1.font.size = Pt(12.0 if len(title) <= 6 else 10.4)
    r1.font.bold = True
    r1.font.color.rgb = title_color

    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        p2.line_spacing = 1.05
        p2.space_before = Pt(1.5)
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = FONT_SANS
        r2.font.size = Pt(8.8)
        r2.font.color.rgb = MUTED
    return shape


def _add_badge_circle(
    slide,
    cx: float,
    cy: float,
    num_text: str,
    fill_color: RGBColor = SEV_CRIT,
    diam: float = 0.28,
):
    """Small circular step-number badge on graph edges or callout cards."""
    shape = slide.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(cx - diam / 2.0),
        Inches(cy - diam / 2.0),
        Inches(diam),
        Inches(diam),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.fill.background()
    _strip_shadow(shape)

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
    r.font.name = FONT_SANS
    r.font.size = Pt(9.5)
    r.font.bold = True
    r.font.color.rgb = WHITE
    return shape


def _add_arrow(
    slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: RGBColor = NAVY_SOFT,
    pt: float = 2.2,
    dashed: bool = False,
    arrow_end: bool = True,
):
    """Draw a clean directional connector with optional dash and triangle head."""
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    conn.line.color.rgb = color
    conn.line.width = Pt(pt)
    ln = conn.line._get_or_add_ln()
    if dashed:
        dash = OxmlElement("a:prstDash")
        dash.set("val", "dash")
        ln.append(dash)
    if arrow_end:
        tail = OxmlElement("a:tailEnd")
        tail.set("type", "triangle")
        tail.set("w", "sm" if pt >= 5.5 else "med")
        tail.set("len", "sm" if pt >= 5.5 else "med")
        ln.append(tail)
    _strip_shadow(conn)
    return conn


def _add_curved_arrow(
    slide,
    x1: float,
    y1: float,
    cx1: float,
    cy1: float,
    cx2: float,
    cy2: float,
    x2: float,
    y2: float,
    color: RGBColor = NAVY_SOFT,
    pt: float = 2.4,
    dashed: bool = False,
    arrow_end: bool = True,
):
    """Draw a smooth rounded cubic Bezier curved arrow via native OOXML <a:custGeom>."""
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
        return (
            int(round((px - min_x) * emu)),
            int(round((py - min_y) * emu)),
        )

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


def _add_callout_card(
    slide,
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
) -> list:
    """Compact right-rail numbered note card that animates in with its graph step."""
    bg = _add_rect(slide, left, top, width, height, fill_color=bg_color, line_color=RULE, line_pt=0.6)
    bar = _add_rect(slide, left, top, 0.06, height, fill_color=accent)
    badge = _add_badge_circle(slide, left + 0.28, top + 0.27, num_text, fill_color=accent, diam=0.26)
    head = _add_textbox(
        slide,
        left + 0.48,
        top + 0.13,
        width - 1.38,
        0.28,
        text=title,
        font_name=FONT_SANS,
        font_size=10.8,
        bold=True,
        color=INK,
    )
    tag = _add_textbox(
        slide,
        left + width - 0.92,
        top + 0.14,
        0.84,
        0.24,
        text=sev_tag,
        font_name=FONT_SANS,
        font_size=8.4,
        bold=True,
        color=accent,
        align=PP_ALIGN.RIGHT,
    )
    txt = _add_textbox(
        slide,
        left + 0.16,
        top + 0.45,
        width - 0.26,
        height - 0.50,
        text=body,
        font_name=FONT_SANS,
        font_size=9.7,
        color=MUTED,
        line_spacing=1.18,
    )
    return [bg, bar, badge, head, tag, txt]


def _add_click_fade_animations(slide, click_groups: Sequence[Sequence[int]]) -> None:
    """Inject native ECMA-376 PowerPoint click-by-click Fade-In animations (<p:timing>).

    Each inner sequence of shape_ids appears together on one slide-show click
    (first shape = clickEffect, remaining shapes = withEffect).
    """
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


def _add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str = "",
    font_name: str = FONT_SANS,
    font_size: float = 13.5,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = INK,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    line_spacing: float = 1.2,
    margin_lr: float = 0.02,
    margin_tb: float = 0.02,
):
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
        run.font.name = font_name
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return box


def _add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: Sequence[tuple[str, str]],
    font_size: float = 13.0,
    space_after: float = 8.0,
    lead_color: RGBColor = INK,
    bullet_char: str = "• ",
):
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
        if bullet_char:
            rb = p.add_run()
            rb.text = bullet_char
            rb.font.name = FONT_SANS
            rb.font.size = Pt(font_size)
            rb.font.bold = True
            rb.font.color.rgb = NAVY
        if lead:
            rl = p.add_run()
            rl.text = lead + (" " if body else "")
            rl.font.name = FONT_SANS
            rl.font.size = Pt(font_size)
            rl.font.bold = True
            rl.font.color.rgb = lead_color
        if body:
            rt = p.add_run()
            rt.text = body
            rt.font.name = FONT_SANS
            rt.font.size = Pt(font_size)
            rt.font.color.rgb = INK
    return box


def _add_breadcrumb(slide, active_idx: int) -> None:
    """Subtle top-right 5-stage progress breadcrumb linking the full story."""
    box = slide.shapes.add_textbox(Inches(7.35), Inches(0.28), Inches(5.33), Inches(0.28))
    tf = box.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    for idx, label in enumerate(STAGES):
        if idx > 0:
            sep = p.add_run()
            sep.text = "  ›  "
            sep.font.name = FONT_SANS
            sep.font.size = Pt(9.0)
            sep.font.color.rgb = FAINT
        run = p.add_run()
        run.text = label
        run.font.name = FONT_SANS
        run.font.size = Pt(9.2)
        run.font.bold = idx == active_idx
        run.font.color.rgb = NAVY if idx == active_idx else FAINT


def _add_header(
    slide,
    slide_num: int,
    kicker: str,
    title: str,
    active_stage: int | None = None,
    bridge_next: str = "",
) -> None:
    """Clean single-line assertion header, optional stage breadcrumb, and subtle story footer."""
    _add_textbox(
        slide,
        0.65,
        0.28,
        6.5,
        0.24,
        text=kicker.upper(),
        font_name=FONT_SANS,
        font_size=9.2,
        bold=True,
        color=NAVY_SOFT,
    )
    if active_stage is not None:
        _add_breadcrumb(slide, active_stage)

    _add_textbox(
        slide,
        0.65,
        0.54,
        12.03,
        0.48,
        text=title,
        font_name=FONT_SERIF,
        font_size=20.0,
        bold=True,
        color=NAVY,
        line_spacing=1.06,
    )
    _add_line(slide, 0.65, 1.08, 12.03, height=0.014, color=RULE)

    # Subtle bottom story bridge + page number
    left_footer = bridge_next if bridge_next else "Mohammed Kamal  ·  Candidate Submission (CIS-AI-MER-01)"
    _add_textbox(
        slide,
        0.65,
        7.06,
        10.2,
        0.26,
        text=left_footer,
        font_name=FONT_SANS,
        font_size=9.5,
        italic=bool(bridge_next),
        color=NAVY_SOFT if bridge_next else MUTED,
    )
    _add_textbox(
        slide,
        11.4,
        7.06,
        1.28,
        0.26,
        text=f"{slide_num:02d} / {TOTAL_SLIDES:02d}",
        font_name=FONT_SANS,
        font_size=9.5,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.RIGHT,
    )


def _add_picture_fit(
    slide,
    img_path: Path,
    left: float,
    top: float,
    max_width: float,
    max_height: float,
    center_x: bool = True,
):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    w = max_width
    h = w / ratio
    if h > max_height:
        h = max_height
        w = h * ratio
    x = left + (max_width - w) / 2.0 if center_x else left
    return slide.shapes.add_picture(str(img_path), Inches(x), Inches(top), width=Inches(w), height=Inches(h))


def _set_cell_borders(
    cell,
    top: tuple[str, int] | None = None,
    bottom: tuple[str, int] | None = None,
) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("lnL", "lnR", "lnT", "lnB"):
        existing = tcPr.find(qn(f"a:{tag}"))
        if existing is not None:
            tcPr.remove(existing)
    for tag, spec in (("lnL", None), ("lnR", None), ("lnT", top), ("lnB", bottom)):
        ln = OxmlElement(f"a:{tag}")
        if spec is None:
            ln.append(OxmlElement("a:noFill"))
        else:
            hex_color, width_emu = spec
            ln.set("w", str(width_emu))
            solidFill = OxmlElement("a:solidFill")
            srgbClr = OxmlElement("a:srgbClr")
            srgbClr.set("val", hex_color)
            solidFill.append(srgbClr)
            ln.append(solidFill)
        tcPr.append(ln)


def _add_booktabs_table(
    slide,
    left: float,
    top: float,
    width: float,
    col_widths: Sequence[float],
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    font_size: float = 12.0,
    row_height: float = 0.56,
    header_height: float = 0.42,
    aligns: Sequence[PP_ALIGN] | None = None,
    highlight_rows: set[int] | None = None,
    cell_colors: dict[tuple[int, int], RGBColor] | None = None,
    bold_cells: set[tuple[int, int]] | None = None,
):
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
    for j, cw in enumerate(col_widths):
        tbl.columns[j].width = Inches(cw)
    tbl.rows[0].height = Inches(header_height)
    for i in range(1, n_rows):
        tbl.rows[i].height = Inches(row_height)

    for j, htxt in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = TINT_BG
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.10)
        cell.margin_right = Inches(0.10)
        _set_cell_borders(cell, top=("143E6B", 18000), bottom=("143E6B", 12000))
        p = cell.text_frame.paragraphs[0]
        p.alignment = aligns[j] if aligns else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT_SANS
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = NAVY

    highlight_rows = highlight_rows or set()
    cell_colors = cell_colors or {}
    bold_cells = bold_cells or set()
    for i, row_vals in enumerate(rows):
        is_last = i == len(rows) - 1
        bg = ROW_HI if i in highlight_rows else (ROW_ALT if i % 2 == 1 else WHITE)
        for j, val in enumerate(row_vals):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.10)
            cell.margin_right = Inches(0.10)
            bottom_border = ("143E6B", 18000) if is_last else ("E2E8F0", 6500)
            _set_cell_borders(cell, top=None, bottom=bottom_border)
            p = cell.text_frame.paragraphs[0]
            p.alignment = aligns[j] if aligns else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = val
            r.font.name = FONT_SANS
            r.font.size = Pt(font_size)
            r.font.bold = (i in highlight_rows and j == 0) or ((i, j) in bold_cells)
            r.font.color.rgb = cell_colors.get((i, j), INK)
    return table_shape


# --- Slide Builders (Connected 5-Stage Story, Low Text, Calm Light Mode) ---


def build_slide_01(prs: PresentationType) -> None:
    """Slide 1: Clean Editorial Cover (Zero False Affiliation)."""
    slide = _new_slide(prs)
    _add_rect(slide, 0.0, 0.0, 0.16, 7.5, fill_color=NAVY)

    _add_textbox(
        slide,
        0.95,
        1.25,
        11.2,
        0.32,
        text="CANDIDATE SUBMISSION  ·  RESEARCH ASSISTANT (AI) TAKE-HOME CHALLENGE  ·  CIS-AI-MER-01",
        font_name=FONT_SANS,
        font_size=10.5,
        bold=True,
        color=NAVY_SOFT,
    )
    _add_textbox(
        slide,
        0.95,
        1.78,
        11.2,
        1.75,
        text="Does Rubric-Aware Prompting Improve\nCriterion-Level LLM Essay Scoring?",
        font_name=FONT_SERIF,
        font_size=36.0,
        bold=True,
        color=NAVY,
        line_spacing=1.18,
    )
    _add_textbox(
        slide,
        0.95,
        3.62,
        10.8,
        0.52,
        text="A Pre-Registered Experiment & Forensic Error Audit on the ELLIPSE Corpus",
        font_name=FONT_SANS,
        font_size=18.0,
        color=MUTED,
    )
    _add_line(slide, 0.95, 4.46, 11.4, height=0.016, color=RULE)

    _add_textbox(
        slide,
        0.95,
        4.74,
        9.5,
        0.42,
        text="Mohammed Kamal  ·  December 2026",
        font_name=FONT_SANS,
        font_size=15.0,
        bold=True,
        color=INK,
    )
    _add_textbox(
        slide,
        0.95,
        5.28,
        10.8,
        0.55,
        text="Research Question #1  ·  gemini-3.5-flash-lite (Free Tier, $0)  ·  1,070 Cached Calls  ·  100% Reproducible",
        font_name=FONT_SANS,
        font_size=12.0,
        color=MUTED,
    )

    _set_notes(
        slide,
        "Timing: ~0:45.\n"
        "Hello everyone. I am Mohammed Kamal, presenting my take-home investigation for CIS-AI-MER-01 on "
        "Research Question #1: Does rubric-aware prompting improve criterion-level LLM essay scoring on the "
        "ELLIPSE corpus? Rather than jumping straight into prompting, I treated this as a five-stage scientific "
        "investigation — let me start with our full roadmap so you can see how each stage drove the next.",
    )


def build_slide_02(prs: PresentationType) -> None:
    """Slide 2: Light, Clean 5-Step Presentation Outline (Zero Internal Repo Jargon)."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        2,
        "Presentation Outline",
        "Five steps from dataset audit to live evaluation",
        bridge_next="Step 1: How the ELLIPSE corpus was built — and where critical biases entered →",
    )

    _add_textbox(
        slide,
        0.65,
        1.28,
        12.03,
        0.34,
        text="Research Question #1: Does rubric-aware prompting improve criterion-level LLM essay scoring on the ELLIPSE corpus?",
        font_name=FONT_SANS,
        font_size=12.5,
        italic=True,
        color=MUTED,
    )

    outline = [
        ("01", "Dataset & Audit", "How ELLIPSE was built, filtered, and where bias entered.", NAVY),
        ("02", "Experimental Design", "Controlled prompting conditions, hypotheses, and baselines.", NAVY),
        ("03", "Main Results", "Rubric gains, the calibration twist, and mechanistic tests.", GREEN),
        ("04", "Error Forensics", "Trait separation, run stability, and why the model is harsh.", AMBER),
        ("05", "Demo & Next Steps", "Live interactive scoring app, limitations, and calibration plan.", NAVY_SOFT),
    ]

    col_w = 2.22
    gap = 0.23
    start_x = 0.65
    top_y = 2.42

    for i, (num, title, desc, accent) in enumerate(outline):
        x = start_x + i * (col_w + gap)

        # Clean flat numbered square
        _add_rect(slide, x, top_y, 0.56, 0.56, fill_color=accent)
        _add_textbox(
            slide,
            x,
            top_y + 0.09,
            0.56,
            0.38,
            text=num,
            font_name=FONT_SERIF,
            font_size=15.0,
            bold=True,
            color=WHITE,
            align=PP_ALIGN.CENTER,
        )

        # Connector hairline + arrow to next step
        if i < 4:
            _add_line(slide, x + 0.64, top_y + 0.28, col_w - 0.66, height=0.020, color=RULE)
            _add_textbox(
                slide,
                x + col_w + 0.01,
                top_y + 0.08,
                gap - 0.02,
                0.38,
                text="→",
                font_name=FONT_SANS,
                font_size=14.0,
                bold=True,
                color=NAVY_SOFT,
                align=PP_ALIGN.CENTER,
            )

        # Light airy card with topic title + 1 simple sentence
        _add_rect(slide, x, top_y + 0.80, col_w, 2.04, fill_color=TINT_BG, line_color=RULE, line_pt=0.6)
        _add_rect(slide, x, top_y + 0.80, col_w, 0.05, fill_color=accent)
        _add_textbox(slide, x + 0.16, top_y + 1.02, col_w - 0.32, 0.42, title, FONT_SANS, 13.8, bold=True, color=NAVY)
        _add_textbox(
            slide,
            x + 0.16,
            top_y + 1.50,
            col_w - 0.32,
            1.15,
            text=desc,
            font_name=FONT_SANS,
            font_size=11.6,
            color=MUTED,
            line_spacing=1.28,
        )

    _set_notes(
        slide,
        "Timing: ~0:45.\n"
        "Here is the simple five-step outline we will follow today: First, how the ELLIPSE dataset itself was built "
        "and where critical selection and rater biases entered. Second, our controlled single-factor experimental "
        "design. Third, our main findings — including an unexpected calibration twist. Fourth, a forensic error "
        "audit explaining trait separation, stability, and harshness. Finally, our live demo and concrete next "
        "experiment.",
    )


def build_slide_03(prs: PresentationType) -> None:
    """Slide 3: Stage 1 — Unified Rounded-Curve Animated ELLIPSE Pipeline & Key Biases."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        3,
        "Stage 1 · ELLIPSE Dataset Pipeline & Key Biases",
        "How 600k essays & 38 rubrics became 6,482 — and where bias entered",
        active_stage=0,
        bridge_next="Click [1]–[4] in Slide Show  ·  Stage 1 → Stage 2: How these findings shaped our experimental design →",
    )

    # Clean Qualitative Color Legend (Zero numeric severity scores!)
    _add_textbox(slide, 0.65, 1.18, 1.85, 0.24, "Highlight Legend:", FONT_SANS, 9.6, bold=True, color=MUTED)
    _add_curved_arrow(slide, 2.22, 1.31, 2.38, 1.24, 2.52, 1.24, 2.68, 1.31, color=SEV_MED, pt=3.4, arrow_end=False)
    _add_textbox(slide, 2.76, 1.18, 1.30, 0.24, "Moderate Bias", FONT_SANS, 9.4, bold=True, color=SEV_MED)
    _add_curved_arrow(slide, 4.18, 1.31, 4.34, 1.24, 4.48, 1.24, 4.66, 1.31, color=SEV_CRIT, pt=6.2, arrow_end=False)
    _add_textbox(slide, 4.74, 1.18, 1.35, 0.24, "High Severity", FONT_SANS, 9.6, bold=True, color=SEV_CRIT)
    _add_curved_arrow(slide, 6.18, 1.31, 6.34, 1.24, 6.48, 1.24, 6.64, 1.31, color=GREEN, pt=3.0, arrow_end=False)
    _add_textbox(slide, 6.72, 1.18, 1.40, 0.24, "Sealed Evaluation", FONT_SANS, 9.4, bold=True, color=GREEN)
    _add_textbox(
        slide,
        9.20,
        1.18,
        3.48,
        0.24,
        text="Animated step-by-step on click [1]–[4]",
        font_name=FONT_SANS,
        font_size=9.2,
        italic=True,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
    )

    # Starting Input Nodes (visible immediately on slide entry)
    _add_node_circle(slide, 1.20, 2.38, 1.04, "600k", "US Essays", border_color=NAVY, border_pt=2.5)
    _add_node_circle(slide, 1.20, 4.22, 1.04, "18P / 38R", "Lit & Rubrics", border_color=NAVY, border_pt=2.5)

    # --- CLICK 1: Student Essays -> 3 Filters -> 8,890 Candidates (Moderate Bias) ---
    c1 = [
        _add_curved_arrow(slide, 1.75, 2.36, 2.32, 2.08, 2.74, 2.08, 3.24, 2.36, color=SEV_MED, pt=3.6),
        _add_textbox(slide, 1.82, 1.84, 1.38, 0.24, "3 Filters", FONT_SANS, 9.8, bold=True, color=INK, align=PP_ALIGN.CENTER),
        _add_textbox(slide, 1.74, 2.40, 1.54, 0.24, "ELL · Demo · ≥75%", FONT_SANS, 8.6, bold=True, color=SEV_MED, align=PP_ALIGN.CENTER),
        _add_badge_circle(slide, 2.50, 2.16, "1", fill_color=SEV_MED, diam=0.28),
        _add_node_circle(slide, 3.80, 2.38, 1.02, "8,890", "Candidates", border_color=SEV_MED, border_pt=2.8),
    ]
    c1.extend(
        _add_callout_card(
            slide,
            0.65,
            5.48,
            2.86,
            1.28,
            "1",
            "3-Filter Selection",
            "Moderate",
            "Binary ELL + ≥75% spell clips weak beginners (1.0–1.5 scarce).",
            SEV_MED,
            MED_BG,
        )
    )

    # --- CLICK 2: 18 Papers & 38 Rubrics -> Selection & Boards -> 7 Scales (1–5) (Moderate Bias) ---
    c2 = [
        _add_curved_arrow(slide, 1.75, 4.24, 2.32, 4.52, 2.74, 4.52, 3.24, 4.24, color=SEV_MED, pt=3.6),
        _add_textbox(slide, 1.74, 3.92, 1.54, 0.24, "Selection & Boards", FONT_SANS, 9.2, bold=True, color=INK, align=PP_ALIGN.CENTER),
        _add_textbox(slide, 1.74, 4.54, 1.54, 0.24, "Grammar vague (34w)", FONT_SANS, 8.5, bold=True, color=SEV_MED, align=PP_ALIGN.CENTER),
        _add_badge_circle(slide, 2.50, 4.42, "2", fill_color=SEV_MED, diam=0.28),
        _add_node_circle(slide, 3.80, 4.22, 1.02, "7 Scales", "1–5 Rubric", border_color=SEV_MED, border_pt=2.8),
    ]
    c2.extend(
        _add_callout_card(
            slide,
            3.71,
            5.48,
            2.86,
            1.28,
            "2",
            "Rubric Selection",
            "Moderate",
            "38 rubrics narrowed to 7 scales (1–5); Grammar left vague (34w).",
            SEV_MED,
            MED_BG,
        )
    )

    # --- CLICK 3: Converge -> 8,890 Rated Pool -> MFRM (High Severity) -> -2,408 Dropped (27%) ---
    c3 = [
        _add_curved_arrow(slide, 4.34, 2.46, 4.92, 2.60, 5.10, 3.04, 5.42, 3.20, color=NAVY_SOFT, pt=2.4),
        _add_curved_arrow(slide, 4.34, 4.14, 4.92, 4.00, 5.10, 3.56, 5.42, 3.40, color=NAVY_SOFT, pt=2.4),
        _add_node_circle(slide, 5.98, 3.30, 1.04, "8,890", "2 Raters", border_color=SEV_CRIT, border_pt=3.0),
        _add_textbox(slide, 5.42, 3.88, 1.12, 0.24, "κ < 0.60!", FONT_SANS, 9.2, bold=True, color=SEV_CRIT, align=PP_ALIGN.CENTER),
        # Thick crimson curved arrow into MFRM
        _add_curved_arrow(slide, 6.54, 3.30, 6.84, 3.16, 7.06, 3.16, 7.34, 3.30, color=SEV_CRIT, pt=6.0),
        _add_node_circle(slide, 7.94, 3.30, 1.12, "MFRM", "Infit Filter", border_color=SEV_CRIT, border_pt=3.6, title_color=SEV_CRIT),
        # Thick crimson sweeping curve UP to -2,408 Dropped
        _add_curved_arrow(slide, 8.28, 2.76, 8.54, 2.08, 8.88, 1.94, 9.30, 1.96, color=SEV_CRIT, pt=6.4),
        _add_badge_circle(slide, 8.64, 2.22, "3", fill_color=SEV_CRIT, diam=0.30),
        _add_node_circle(
            slide,
            9.88,
            1.96,
            1.02,
            "−2,408",
            "27% Cut",
            border_color=SEV_CRIT,
            border_pt=3.2,
            title_color=SEV_CRIT,
            dashed=True,
        ),
        _add_textbox(slide, 10.46, 1.72, 1.48, 0.48, "Drops valid\nspiky essays!", FONT_SANS, 8.8, bold=True, color=SEV_CRIT, line_spacing=1.15),
    ]
    c3.extend(
        _add_callout_card(
            slide,
            6.77,
            5.48,
            2.86,
            1.28,
            "3",
            "Low κ & MFRM Cut",
            "High",
            "All 7 κ < 0.60; MFRM cut 27% on Infit, dropping 100%-agreed spiky essays.",
            SEV_CRIT,
            CRIT_BG,
        )
    )

    # --- CLICK 4: High Severity Lower Bypass + 6,482 Final -> Train (3,911) & Test (2,571) ---
    c4 = [
        # Moderate smooth kept curve MFRM -> 6,482
        _add_curved_arrow(slide, 8.54, 3.34, 8.88, 3.40, 9.08, 3.52, 9.36, 3.60, color=SEV_MED, pt=3.4),
        _add_textbox(slide, 8.56, 3.10, 0.86, 0.24, "73% kept", FONT_SANS, 8.6, bold=True, color=MUTED, align=PP_ALIGN.CENTER),
        # Thick crimson sweeping LOWER BYPASS curve under MFRM into 6,482
        _add_curved_arrow(slide, 8.06, 3.90, 8.38, 4.94, 9.52, 4.94, 9.86, 4.24, color=SEV_CRIT, pt=6.4),
        _add_badge_circle(slide, 8.96, 4.68, "4", fill_color=SEV_CRIT, diam=0.30),
        _add_textbox(
            slide,
            7.40,
            4.86,
            3.12,
            0.26,
            text="13 rater severity levels left unadjusted!",
            font_name=FONT_SANS,
            font_size=8.8,
            bold=True,
            color=SEV_CRIT,
            align=PP_ALIGN.CENTER,
        ),
        _add_node_circle(slide, 9.96, 3.66, 1.10, "6,482", "Final Corpus", border_color=NAVY, border_pt=3.0),
        # Smooth split curves -> Train (3,911) & Test (2,571)
        _add_curved_arrow(slide, 10.52, 3.48, 10.98, 3.24, 11.16, 2.86, 11.54, 2.76, color=NAVY_SOFT, pt=2.8),
        _add_node_circle(slide, 12.10, 2.72, 0.98, "3,911", "Train", border_color=NAVY, border_pt=2.6),
        _add_curved_arrow(slide, 10.52, 3.84, 10.98, 4.08, 11.16, 4.44, 11.54, 4.52, color=GREEN, pt=3.0),
        _add_node_circle(slide, 12.10, 4.54, 0.98, "2,571", "Test", border_color=GREEN, border_pt=3.0, title_color=GREEN),
        _add_textbox(slide, 11.52, 5.06, 1.16, 0.22, "Sealed Eval", FONT_SANS, 8.6, bold=True, color=GREEN, align=PP_ALIGN.CENTER),
    ]
    c4.extend(
        _add_callout_card(
            slide,
            9.83,
            5.48,
            2.85,
            1.28,
            "4",
            "Rater Noise Bypass",
            "High",
            "Raw (R1+R2)/2 published despite 0.79-pt rater gap (proven on Test: p=9.5e-7).",
            SEV_CRIT,
            CRIT_BG,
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
        "Timing: ~2:00 (Animated step-by-step on click: 4 smooth clicks).\n"
        "Before touching any LLM, we audited how ELLIPSE was built from scratch — orange curves mark moderate biases, "
        "bold red curves mark high-severity issues.\n"
        "[Click 1] Top track: From 600,000 U.S. state essays, 3 automated filters (binary state ELL, demographics, "
        "and ≥75% English spelling) selected 8,890 candidate essays across 44 prompts. That filtering introduced "
        "selection bias: weak beginners (1.0-1.5 scores) became scarce (only 2 essays at Vocab=1.0 in train). "
        "(Note: 9 non-English/gibberish rows bypassed the spelling filter but were caught by human 0/0 scores; "
        "zero survive in train/test, though this motivated guardrails in our live demo.)\n"
        "[Click 2] Bottom track: The authors reviewed 18 published papers and 38 rubrics, narrowed them via teacher "
        "and SLA boards into 7 integer scales (1-5). Here too there is rubric asymmetry: Grammar received only 34 "
        "vague words vs. 99-122 words for other traits — which directly motivated Hypothesis H2.\n"
        "[Click 3] HIGH SEVERITY: Two trained raters scored all 8,890 essays, but ALL 7 scales missed κ=0.60 "
        "(0.518-0.599). To salvage reliability, authors applied unidimensional MFRM (Facets) and cut 2,408 essays "
        "(27.1%) outside Infit [0.6, 1.4] — throwing away valid spiky essays with 100% human agreement (e.g., Row "
        "6942: [3,4,3,3,3,2,2]).\n"
        "[Click 4] HIGH SEVERITY BYPASS: MFRM found 13 distinct rater severity strata (0.79-pt gap: rater_9=2.67 vs. "
        "rater_19=3.46), yet published raw unadjusted (R1+R2)/2 scores instead of MFRM Fair Averages! That rater "
        "noise bypassed MFRM straight into the final 6,482 essays (3,911 Train for audit + 2,571 sealed Test — where "
        "we later proved train rater harshness predicts sealed test LLM residuals at ρ=+0.338, p=9.54e-7).",
    )


def build_slide_04(prs: PresentationType) -> None:
    """Slide 4: Stage 2 — Single-Factor Design & Pre-Registered Lock."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        4,
        "Stage 2 · Pre-Registered Experimental Design",
        "Commit 63c3394 locked four hypotheses and an exact-token control",
        active_stage=1,
        bridge_next="Stage 2 → Stage 3: With the design locked, we ran all 1,050 free-tier API calls — here is the twist →",
    )

    # Top clean 3-row single-factor control table
    _add_booktabs_table(
        slide,
        left=0.65,
        top=1.32,
        width=12.03,
        col_widths=[1.75, 1.45, 1.95, 6.88],
        headers=["Condition", "Rubric Words", "Mean Input Tokens", "What It Controls & Tests"],
        rows=[
            ["Full Rubric", "553", "1,567", "Official ELLIPSE 1–5 descriptors (JSON, 3 typo fixes) · Treatment"],
            ["Names-Only", "6", "710", "Trait names + 1–5 scale only · Tests H1a (rubric benefit)"],
            ["Shuffled", "553", "1,567 (Exact)", "0-fixed-point bijection across traits · Exact token match · Tests H1b & H3"],
        ],
        font_size=12.2,
        row_height=0.58,
        header_height=0.42,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        highlight_rows={0},
        bold_cells={(0, 0), (1, 0), (2, 0), (2, 2)},
        cell_colors={(2, 2): NAVY},
    )

    # Bottom clean 2-column split: Left = 4 Pre-Registered Hypotheses | Right = Compute & Reproducibility
    _add_line(slide, 6.66, 3.88, 0.012, height=2.82, color=RULE)

    _add_textbox(slide, 0.65, 3.82, 5.75, 0.32, "Pre-Registered Hypotheses (Commit 63c3394)", FONT_SANS, 13.5, bold=True, color=NAVY)
    _add_bullets(
        slide,
        0.65,
        4.22,
        5.75,
        2.55,
        [
            ("H1a:", "Full Rubric > Names-Only on macro QWK & MAE."),
            ("H1b:", "Full Rubric > Shuffled control on macro QWK."),
            ("H2:", "Detailed rubrics (99–122w) gain more than 34w Grammar."),
            ("H3:", "Shuffled shifts correlation toward swapped source s(c)."),
        ],
        font_size=12.5,
        space_after=9.0,
        lead_color=NAVY,
        bullet_char="",
    )

    _add_textbox(slide, 6.95, 3.82, 5.73, 0.32, "Model, Split & Reproducibility", FONT_SANS, 13.5, bold=True, color=NAVY)
    _add_bullets(
        slide,
        6.95,
        4.22,
        5.73,
        2.55,
        [
            ("Model ($0):", "gemini-3.5-flash-lite (AI Studio Free Tier; 0 / 1,070 schema errors)."),
            ("Locked Split:", "Stratified N = 200 (seed = 42; 39/44 prompts; single-trait CI < ±0.10)."),
            ("Benchmarks:", "Mean / TF-IDF floors vs. 0.511 subset & 0.562 paper human ceilings."),
            ("Reproducible:", "reproduce.py (~11s offline) · --verify-live 2 = 100% exact match."),
        ],
        font_size=12.3,
        space_after=9.0,
    )

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "In Stage 2 we locked PREREGISTRATION.md at commit 63c3394. Only the rubric block changes across three "
        "conditions: Full and Shuffled match to the exact token — 1,567 input tokens — ruling out prompt length "
        "completely. We selected gemini-3.5-flash-lite on Google AI Studio's free tier because it enforces native "
        "Pydantic JSON at $0 (unlike Groq's 200K TPD cap or Cerebras's card-gated trial). Our locked stratified "
        "N=200 test split keeps single-trait 95% CIs under +/-0.10, all tests use 10,000 paired bootstraps + "
        "Holm-Bonferroni Wilcoxon, and reproduce.py reproduces everything offline in 11 seconds with 100% live match.",
    )


def build_slide_05(prs: PresentationType) -> None:
    """Slide 5: Stage 3 (Part A) — Main Result & The Surprising H1b Twist."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        5,
        "Stage 3 · Main Results (H1a & H1b)",
        "Full beats Names (+0.085) — so why did Shuffled win raw QWK?",
        active_stage=2,
        bridge_next="Wait — does the model actually read the rubric at all? Next: H2 & H3 mechanistic tests →",
    )

    _add_picture_fit(slide, FIG_DIR / "fig1_main_comparison.png", left=0.55, top=1.22, max_width=12.23, max_height=4.05)

    # 3 crisp short punchy callouts across bottom (no paragraphs!)
    cards = [
        (0.65, GREEN, TINT_BG, "1 · H1a Won (All 6/6 Traits)", "ΔQWK = +0.085 · p < 10⁻¹⁰ · r_rb = −0.871\nCohesion reaches 0.509 (human = 0.521)."),
        (4.80, AMBER, WARM_BG, "2 · H1b Refuted on Raw QWK", "Shuffled 0.402 > Full 0.345 — yet Full\nbeats Shuffled on Pearson r (0.632) 6/6!"),
        (8.95, NAVY, TINT_BG, "3 · The Calibration Confound", "Shuffled softens −0.72 → −0.58 harshness.\nMean-alignment lifts Full → 0.588* (> human)."),
    ]
    for x, bar_col, bg_col, head, body in cards:
        _add_rect(slide, x, 5.42, 3.73, 1.44, fill_color=bg_col)
        _add_rect(slide, x, 5.42, 0.06, 1.44, fill_color=bar_col)
        _add_textbox(slide, x + 0.18, 5.52, 3.45, 0.30, head, FONT_SANS, 12.2, bold=True, color=bar_col)
        _add_textbox(slide, x + 0.18, 5.86, 3.45, 0.90, body, FONT_SANS, 11.4, color=INK, line_spacing=1.28)

    _set_notes(
        slide,
        "Timing: ~2:00 (Centerpiece twist of the talk).\n"
        "Now Stage 3 — what happened when we unsealed the test results? First, H1a is a clean sweep: Full Rubric "
        "beats Names-Only on all six criteria (+0.085 QWK, -0.180 MAE, every Holm p < 1e-10), with Cohesion hitting "
        "0.509 right against the 0.521 human ceiling. Then came the surprise twist: H1b was refuted on raw QWK — "
        "Shuffled scored 0.402 versus Full's 0.345! Instead of sweeping that under the rug, Panel B unlocks the "
        "exact mechanism. On bias-free Pearson r, the true ranking order holds on all six criteria: Full 0.632 > "
        "Names 0.626 > Shuffled 0.609. Why did Shuffled win raw QWK? Because zero-shot Gemini grades 0.72 points "
        "harsher than ELLIPSE humans. Semantic conflict under Shuffled softens predictions by +0.14 points toward "
        "the human center across correlated traits (Halo r = 0.65). Remove only that scalar offset and Full jumps "
        "to 0.588 — surpassing both human ceilings (0.511 and 0.562).",
    )


def build_slide_06(prs: PresentationType) -> None:
    """Slide 6: Stage 3 (Part B) — H2 & H3 Mechanistic Proofs."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        6,
        "Stage 3 · Mechanistic Tests (H2 & H3)",
        "Does the model actually read the rubric? H2 & H3 say: partially",
        active_stage=2,
        bridge_next="Stage 3 → Stage 4: If it reads rubrics partially, can it separate traits & why is it −0.72 harsher? →",
    )

    _add_picture_fit(slide, FIG_DIR / "fig2_h2_h3_mechanisms.png", left=0.55, top=1.22, max_width=12.23, max_height=4.05)

    _add_line(slide, 6.66, 5.48, 0.012, height=1.32, color=RULE)

    _add_textbox(slide, 0.65, 5.42, 5.75, 0.30, "H2 (Panel A) · Rubric Detail Matters — Borderline Yes", FONT_SANS, 12.6, bold=True, color=NAVY)
    _add_textbox(
        slide,
        0.65,
        5.76,
        5.75,
        1.05,
        text="Detailed criteria (99–122w) gain +0.097 vs. +0.064 on 34w Grammar (diff = +0.033, CI [+0.0001, +0.065]). Modest support — 104w Phraseology gained +0.050.",
        font_name=FONT_SANS,
        font_size=11.8,
        color=INK,
        line_spacing=1.26,
    )

    _add_textbox(slide, 6.92, 5.42, 5.75, 0.30, "H3 (Panel B) · Rubric vs. Name-Prior Tug-of-War", FONT_SANS, 12.6, bold=True, color=NAVY)
    _add_textbox(
        slide,
        6.92,
        5.76,
        5.75,
        1.05,
        text="Own-trait r drops (−0.023); source r rises (+0.011; Conv←phra +0.076). Obeys swapped text on some essays (006BBA75CDC8) but reverts to names on others (2652194CF346).",
        font_name=FONT_SANS,
        font_size=11.8,
        color=INK,
        line_spacing=1.26,
    )

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "To check whether the model truly reads the descriptors, we tested H2 and H3. On Panel A, detailed rubrics "
        "do gain more (+0.097 vs +0.064 on 34-word Grammar), with a borderline positive CI starting at +0.0001. "
        "On Panel B, shuffling drops own-trait correlation (-0.023) and pulls correlation toward the swapped source "
        "(+0.076 on Conventions<-phraseology), but inspecting individual outputs explains why the macro effect is "
        "modest: on some essays like 006BBA75CDC8 the model literally grades vocabulary under the syntax field, "
        "while on others like 2652194CF346 its pre-trained name prior overrides the swapped text.",
    )


def build_slide_07(prs: PresentationType) -> None:
    """Slide 7: Stage 4 (Part A) — Halo/MTMM, Causal Perturbation & Stability (Big Numbers)."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        7,
        "Stage 4 · Forensics — Trait Separation & Stability",
        "Strong Halo (0.80), yet Full stays most stable & isolates mechanics 3.36×",
        active_stage=3,
        bridge_next="Still one big mystery left: WHY is the LLM −0.72 points harsher than humans? →",
    )

    _add_picture_fit(slide, FIG_DIR / "fig3_halo_mtmm.png", left=0.55, top=1.20, max_width=12.23, max_height=3.85)

    # 3 clean BIG-STAT editorial callouts (minimal words, maximum impact)
    stats = [
        (0.65, NAVY, "0.65 → 0.80", "Halo Amplified, Better MTMM", "99% of LLM essays stay within 1.0-pt spread,\nyet Full wins 3/6 MTMM (Conventions p < 0.05)."),
        (4.80, GREEN, "3.36× Selective", "Causal Break-Conventions (n = 20)", "Conventions drops −1.025 (85%) vs. 0.305\nother-5 spillover (Wilcoxon p = 3.6 × 10⁻⁴)."),
        (8.95, NAVY_SOFT, "ICC = 0.874", "Highest k = 3 Stability (temp = 0.2)", "Lowest SD (0.101), 99.8% within 0.5 pts.\nShuffled adds jitter (ICC = 0.844, SD = 0.125)."),
    ]
    for idx, (x, col, big, label, sub) in enumerate(stats):
        if idx > 0:
            _add_line(slide, x - 0.18, 5.26, 0.012, height=1.55, color=RULE)
        _add_textbox(slide, x, 5.18, 3.80, 0.44, big, FONT_SERIF, 22.0, bold=True, color=col)
        _add_textbox(slide, x, 5.64, 3.80, 0.28, label, FONT_SANS, 12.0, bold=True, color=INK)
        _add_textbox(slide, x, 5.94, 3.80, 0.88, sub, FONT_SANS, 11.0, color=MUTED, line_spacing=1.24)

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "Entering Stage 4 Forensics: can the model separate the six criteria and stay consistent? The heatmaps show "
        "a clear limitation — the LLM amplifies human Halo from 0.65 to 0.80. Yet Full Rubric still improves MTMM "
        "diagonal dominance to 3/6, with statistically significant separation on Conventions. Even better, our "
        "controlled Break-Conventions perturbation on 20 test essays proves causal isolation: stripping punctuation "
        "and capitals drops Conventions by -1.025 versus 0.305 across other traits — 3.36x selectivity (p = 3.6e-4). "
        "And across k=3 stochastic runs, Full Rubric is strictly the most reliable condition at ICC = 0.874.",
    )


def build_slide_08(prs: PresentationType) -> None:
    """Slide 8: Stage 4 (Part B) — Solving the -0.72 Harshness Mystery."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        8,
        "Stage 4 · Forensics — Solving the Harshness Mystery",
        "Four proofs: 4.0 ceiling, human harshness, PII penalty & ELL leniency",
        active_stage=3,
        bridge_next="Stage 4 → Stage 5: Every forensic finding is built directly into our live Streamlit demo →",
    )

    _add_picture_fit(slide, FIG_DIR / "fig4_error_diagnostics.png", left=0.55, top=1.20, max_width=12.23, max_height=3.80)

    # Clean 4-column forensic evidence strip (1 crisp line each)
    proofs = [
        ("Hard 4.0 Ceiling", "0.0% at 4.5–5.0", "Bias worsens from −0.31 (Low) to −0.95 (High).", NAVY),
        ("MFRM Audit Confirmed", "ρ = +0.338 (p = 9.5e-7)", "Train rater harshness predicts sealed test errors.", GREEN),
        ("Hidden PII Penalty", "−0.21 Conv (p = 0.042)", "Zero length bias (p = 0.54), yet PII tags hurt Conv.", AMBER),
        ("Quotes Are Faithful", "88.9% Exact Verbatim", "2652194CF346 cites real errors → native vs. ELL bar.", NAVY_SOFT),
    ]
    for idx, (head, stat, desc, col) in enumerate(proofs):
        x = 0.65 + idx * 3.06
        if idx > 0:
            _add_line(slide, x - 0.14, 5.20, 0.012, height=1.62, color=RULE)
        _add_textbox(slide, x, 5.14, 2.86, 0.26, head, FONT_SANS, 11.5, bold=True, color=INK)
        _add_textbox(slide, x, 5.42, 2.86, 0.34, stat, FONT_SERIF, 13.8, bold=True, color=col)
        _add_textbox(slide, x, 5.82, 2.86, 0.96, desc, FONT_SANS, 10.8, color=MUTED, line_spacing=1.24)

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "Now the mystery: why is zero-shot Gemini -0.72 points harsher than humans? Four forensic proofs. "
        "First, Panel A shows it never uses 4.5 or 5.0 (hard 4.0 ceiling), driving -0.95 bias in the High band. "
        "Second, Panel B directly confirms our Stage 1 audit prediction on sealed test data: out-of-sample human "
        "rater harshness from train.csv predicts LLM residuals at rho = +0.338, p = 9.54e-7. Third, unlike general "
        "LLM judges we found zero length bias, but essays containing PII placeholders like Generic_Name incur a "
        "hidden -0.21 Conventions penalty (p = 0.042) even when System Rule #5 explicitly forbids it. Fourth, "
        "88.9% of quotes match character-for-character verbatim, and manual inspection of our worst-error essays "
        "(2652194CF346 and 876A94E72E62) proves the LLM is not hallucinating — it cites real grammar flaws under a "
        "native-English standard where ELLIPSE raters apply a lenient Grade 8-12 ELL curve.",
    )


def build_slide_09(prs: PresentationType) -> None:
    """Slide 9: Stage 5 (Part A) — From Findings to Live Interview Demo."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        9,
        "Stage 5 · Live Demo Engineering",
        "Every audit finding is engineered into our live Streamlit app",
        active_stage=4,
        bridge_next="One final slide on limitations & our next experiment — then straight into the 5-minute live demo →",
    )

    pillars = [
        (
            "01",
            "Guardrails First",
            "From Stage 1 Audit",
            NAVY,
            [
                ("Input Hygiene:", "Blocks <10w, non-Latin, Spanish & smash (0/6,482 FP)."),
                ("Injection Flag:", "Detects ‘ignore / give 5.0’ pre-API."),
                ("Deterministic:", "temp = 0.0, seed = 42, bounded retries."),
            ],
        ),
        (
            "02",
            "Tab 1 · Score & Ground",
            "From Stage 3 & 4 Findings",
            NAVY_SOFT,
            [
                ("Any Input:", "Paste, upload .txt, or pick random train essay."),
                ("Compare Live:", "Full, Names-Only, Shuffled, or side-by-side."),
                ("Evidence + Bias:", "Inline highlighted quotes + +0.72 toggle."),
            ],
        ),
        (
            "03",
            "Tab 2 · Perturbation Diff Lab",
            "Built for Modified Essays",
            GREEN,
            [
                ("Stack Edits:", "Break Conventions, Remove Transitions, Pad, Inject."),
                ("Exact Diff:", "Side-by-side red/green tokens + forensics."),
                ("Selectivity:", "Live Target Δ vs. Other-5 Spillover chart."),
            ],
        ),
    ]

    for i, (num, title, origin, accent, bullets) in enumerate(pillars):
        x = 0.65 + i * 4.10
        _add_rect(slide, x, 1.44, 3.82, 4.32, fill_color=TINT_BG, line_color=RULE, line_pt=0.6)
        _add_rect(slide, x, 1.44, 3.82, 0.06, fill_color=accent)
        _add_textbox(slide, x + 0.22, 1.64, 0.55, 0.40, num, FONT_SERIF, 18.0, bold=True, color=accent)
        _add_textbox(slide, x + 0.78, 1.66, 2.86, 0.34, title, FONT_SANS, 14.0, bold=True, color=NAVY)
        _add_textbox(slide, x + 0.78, 2.00, 2.86, 0.26, origin, FONT_SANS, 10.0, italic=True, color=MUTED)
        _add_line(slide, x + 0.22, 2.38, 3.38, height=0.012, color=RULE)
        _add_bullets(slide, x + 0.22, 2.56, 3.38, 3.05, bullets, font_size=12.0, space_after=12.0)

        if i < 2:
            _add_textbox(
                slide,
                x + 3.83,
                3.36,
                0.26,
                0.40,
                text="→",
                font_name=FONT_SANS,
                font_size=16.0,
                bold=True,
                color=NAVY_SOFT,
                align=PP_ALIGN.CENTER,
            )

    _add_line(slide, 0.65, 6.08, 12.03, height=0.014, color=RULE)
    _add_textbox(
        slide,
        0.65,
        6.22,
        12.03,
        0.48,
        text="Launch:  uv run streamlit run demo/app.py   ·   Reuses model/scorer.py & rubric/ellipse_rubric.json directly.",
        font_name=FONT_SANS,
        font_size=12.0,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
    )

    _set_notes(
        slide,
        "Timing: ~1:00.\n"
        "Stage 5 turns every discovery into our live interview app: input guardrails (verified at 0/6,482 false "
        "positives on ELLIPSE), Tab 1 inline highlighted quotes + optional +0.72 calibration reference toggle, and "
        "Tab 2 interactive Original vs. Modified Diff Lab with live Target vs. Spillover chart.",
    )


def build_slide_10(prs: PresentationType) -> None:
    """Slide 10: Stage 5 (Part B) — Limitations, Next Experiment & Final Takeaway."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        10,
        "Stage 5 · Limitations & Next Experiment",
        "Rubrics work — calibrate the scale next (2 × 2 factorial)",
        active_stage=4,
    )

    _add_textbox(slide, 0.65, 1.34, 5.20, 0.34, "Four Honest Limitations", FONT_SANS, 14.0, bold=True, color=NAVY)
    _add_bullets(
        slide,
        0.65,
        1.78,
        5.20,
        2.95,
        [
            ("1. Subset Variance:", "Locked N = 200 / 2,571 widens macro CIs (±0.05)."),
            ("2. Single Model:", "Harshness offset (−0.72) may vary across LLMs."),
            ("3. Pretraining Risk:", "test.csv is sealed, but train.csv was public (2022)."),
            ("4. Corpus Scope:", "Grade 8–12 ELLs only; spiky essays MFRM-pruned."),
        ],
        font_size=12.5,
        space_after=11.0,
        lead_color=NAVY,
        bullet_char="",
    )

    _add_rect(slide, 6.20, 1.34, 6.48, 3.42, fill_color=TINT_BG, line_color=RULE, line_pt=0.6)
    _add_rect(slide, 6.20, 1.34, 0.07, 3.42, fill_color=NAVY)
    _add_textbox(
        slide,
        6.48,
        1.50,
        6.00,
        0.34,
        "Next Experiment · 2 × 2 Anchor-Calibrated Factorial",
        FONT_SANS,
        14.0,
        bold=True,
        color=NAVY,
    )
    _add_bullets(
        slide,
        6.48,
        1.94,
        6.00,
        2.72,
        [
            ("Trigger:", "Scalar alignment already lifts Full from 0.345 → 0.588* (> human)."),
            ("Factors:", "Prompt (Full vs. Shuffled) × Calibration (Zero-Shot vs. 3-Shot train anchors at 1.5, 3.0, 4.5 + affine fit [3, 6])."),
            ("Replication:", "Run across Gemini + open-weight Qwen / Llama."),
            ("Prediction:", "Removes −0.72 bias, restores Full > Shuffled on raw QWK, keeps ICC 0.874 & 3.36× selectivity."),
        ],
        font_size=12.0,
        space_after=8.0,
    )

    _add_line(slide, 0.65, 5.04, 12.03, height=0.018, color=NAVY)
    _add_textbox(
        slide,
        0.65,
        5.18,
        12.03,
        0.64,
        text="Bottom Line: Official rubrics decisively improve ranking (r = 0.632), stability (ICC = 0.874), and accuracy over bare names (+0.085 QWK) — but raw QWK without scale calibration hides that win behind harshness bias.",
        font_name=FONT_SERIF,
        font_size=13.2,
        bold=True,
        color=INK,
        line_spacing=1.22,
    )
    _add_textbox(
        slide,
        0.65,
        5.98,
        12.03,
        0.88,
        text="References:  [1] Mizumoto & Eguchi (2023) · [2] Naismith et al. (2023) · [3] Yancey et al. (2023) · [4] Zheng et al. (2023) · [5] Bannò et al. (2024) · [6] Hashemi et al. (2024) · [7] Crossley et al. (2023) · [8] Landis & Koch (1977) · [9] Wright & Linacre (1994).\nOffline Reproduction: uv run python reproduce.py (~11s; --verify-live 2 = 100% exact match)  |  Switching now to Live Demo & Q&A.",
        font_name=FONT_SANS,
        font_size=9.5,
        color=MUTED,
        line_spacing=1.30,
    )

    _set_notes(
        slide,
        "Timing: ~1:30 (Total talk: ~14:30-15:00).\n"
        "To close cleanly: we note four clear limitations — N=200 subset variance, single model family, 2022 public "
        "exposure of train.csv, and ELLIPSE's Grade 8-12 MFRM-pruned scope. Because removing a single scalar bias "
        "already lifts Full Rubric to 0.588, the exact next experiment is a 2x2 factorial crossing Full vs. Shuffled "
        "with 3-shot stratified train anchors and affine calibration across Gemini plus an open-weight model. "
        "Thank you — let's switch to the live Streamlit demo now.",
    )


def build_presentation(out_path: Path = OUT_PPTX) -> Path:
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
    print(f"Saved 10-slide presentation -> {out_path} ({out_path.stat().st_size:,} bytes)")
    return out_path


if __name__ == "__main__":
    build_presentation()
