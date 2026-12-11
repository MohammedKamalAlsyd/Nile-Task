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
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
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
AMBER = RGBColor(0xB4, 0x53, 0x09)
WARM_BORDER = RGBColor(0xE0, 0xC8, 0x91)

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
    """Slide 2: THE INVESTIGATION KEYMAP (5 Connected Stages — How We Think)."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        2,
        "Investigation Keymap  ·  How We Think",
        "Five connected stages: each finding drove the very next decision",
        bridge_next="Walkthrough begins at Stage 1: What the train-only audit uncovered before any experiment →",
    )

    # Subtle literature gap anchor at top (1 clean line)
    _add_textbox(
        slide,
        0.65,
        1.22,
        12.03,
        0.34,
        text="Literature Gap: Prior AES studies [1–6] pit long rubrics against short bare prompts (confounding length with meaning) and rarely audit human label noise [7].",
        font_name=FONT_SANS,
        font_size=11.5,
        italic=True,
        color=MUTED,
    )

    # 5-stage horizontal connected timeline
    stages_data = [
        (
            "01",
            "Train-Only Audit",
            "Notebook 01 · test sealed",
            NAVY,
            [
                "Leaky English filter",
                "0.79-pt rater severity gap",
                "34w Grammar paradox",
            ],
            "Drove guardrails, H2 & metrics",
        ),
        (
            "02",
            "Locked Design",
            "Commit 63c3394",
            NAVY,
            [
                "Pre-registered H1a–H3",
                "Exact 1,567 = 1,567 tok",
                "Stratified N = 200 ($0)",
            ],
            "Isolated semantics from length",
        ),
        (
            "03",
            "Controlled Test",
            "Notebook 02 · 1,050 calls",
            GREEN,
            [
                "H1a won: +0.085 (6/6)",
                "H1b refuted on raw QWK",
                "Twist: Full won r = 0.632",
            ],
            "Exposed harshness confound",
        ),
        (
            "04",
            "Forensic Audit",
            "Perturbation & Quotes",
            AMBER,
            [
                "Hard 4.0 ceiling (0% ≥ 4.5)",
                "MFRM proof (p = 9.5e-7)",
                "3.36× selectivity · PII −0.21",
            ],
            "Proved bias, not hallucination",
        ),
        (
            "05",
            "Demo & Next",
            "Streamlit + 2×2 Plan",
            NAVY_SOFT,
            [
                "Live 2-tab Diff Lab",
                "Scalar fix → 0.588* QWK",
                "Next: 2×2 anchor study",
            ],
            "Ready for live essays now",
        ),
    ]

    col_w = 2.22
    gap = 0.23
    start_x = 0.65
    top_y = 2.02

    for i, (num, name, src, accent, findings, outcome) in enumerate(stages_data):
        x = start_x + i * (col_w + gap)

        # Stage number pill (clean flat square)
        _add_rect(slide, x, top_y, 0.54, 0.54, fill_color=accent)
        _add_textbox(
            slide,
            x,
            top_y + 0.08,
            0.54,
            0.38,
            text=num,
            font_name=FONT_SERIF,
            font_size=15.0,
            bold=True,
            color=WHITE,
            align=PP_ALIGN.CENTER,
        )

        # Clean horizontal connector segment + arrow between stages (no overhang)
        if i < 4:
            _add_line(slide, x + 0.62, top_y + 0.27, col_w - 0.64, height=0.020, color=RULE)
            _add_textbox(
                slide,
                x + col_w + 0.01,
                top_y + 0.07,
                gap - 0.02,
                0.38,
                text="→",
                font_name=FONT_SANS,
                font_size=14.0,
                bold=True,
                color=NAVY_SOFT,
                align=PP_ALIGN.CENTER,
            )

        # Stage title & artifact source
        _add_textbox(slide, x, top_y + 0.66, col_w, 0.34, name, FONT_SANS, 13.5, bold=True, color=NAVY)
        _add_textbox(slide, x, top_y + 0.98, col_w, 0.28, src, FONT_SANS, 9.8, italic=True, color=MUTED)

        # Clean light panel holding the 3 extracted findings
        _add_rect(slide, x, top_y + 1.34, col_w, 1.98, fill_color=TINT_BG, line_color=RULE, line_pt=0.6)
        _add_rect(slide, x, top_y + 1.34, col_w, 0.05, fill_color=accent)
        _add_bullets(
            slide,
            x + 0.10,
            top_y + 1.48,
            col_w - 0.20,
            1.76,
            [("", f) for f in findings],
            font_size=11.6,
            space_after=10.5,
        )

        # Outcome arrow below box
        _add_textbox(
            slide,
            x,
            top_y + 3.44,
            col_w,
            0.66,
            text="↓\n" + outcome,
            font_name=FONT_SANS,
            font_size=10.8,
            bold=True,
            color=accent,
            align=PP_ALIGN.CENTER,
            line_spacing=1.18,
        )

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "Here is our entire research story in one map. Most prior AES papers pit a long rubric against a short "
        "prompt, confounding prompt length with rubric meaning. We worked strictly in five linked stages: "
        "Stage 1 audited train.csv alone — uncovering a leaky filter, unadjusted human rater harshness, and a "
        "34-word Grammar paradox. Stage 2 locked those insights into PREREGISTRATION.md at commit 63c3394 with an "
        "exact 1,567-token Shuffled control. Stage 3 ran 1,050 calls: H1a won decisively across all six criteria, "
        "but H1b produced a surprising twist — Shuffled beat Full on raw QWK even though Full ranked better on "
        "every single trait. Stage 4 went forensic to uncover the exact root cause: a 4.0 ceiling, human rater "
        "harshness, a hidden PII penalty, and ELL rater leniency — not hallucination. Stage 5 turns every insight "
        "into our live Streamlit Diff Lab and a concrete 2x2 calibration next experiment.",
    )


def build_slide_03(prs: PresentationType) -> None:
    """Slide 3: Stage 1 — Train-Only Audit (Clean 3-Row Finding -> Decision Flow)."""
    slide = _new_slide(prs)
    _add_header(
        slide,
        3,
        "Stage 1 · Train-Only Data Audit",
        "Auditing train.csv first let three real flaws dictate our design",
        active_stage=0,
        bridge_next="Stage 1 → Stage 2: How we locked these findings into commit 63c3394 before touching test.csv →",
    )

    _add_textbox(
        slide,
        0.65,
        1.22,
        12.03,
        0.30,
        text="Zero leakage: explored train.csv (n = 3,911) + non-test raw rater pool (6,316); kept test.csv (2,571; 0 ID overlap) sealed.",
        font_name=FONT_SANS,
        font_size=11.5,
        color=MUTED,
    )

    rows = [
        (
            "01",
            "Leaky Pre-Filter",
            "Raw pool keeps ‘?’, keyboard smash & 323w Spanish essays; train keeps a 14w fragment.",
            "Built strict length, language & gibberish guardrails in live demo.",
        ),
        (
            "02",
            "Unadjusted Human Severity",
            "MFRM pruned 27.1% (100%-agreed spiky essays) yet left a 0.79-pt rater gap unadjusted.",
            "Predicted train rater harshness would correlate with test LLM errors.",
        ),
        (
            "03",
            "34-Word Grammar Paradox",
            "Grammar has 34w (vs. 99–122w) & worst clash (8.6%), yet highest raw QWK (1.39× SD).",
            "Formulated H2 + locked QWK primary alongside MAE and Pearson r.",
        ),
    ]

    # Column labels
    _add_textbox(slide, 0.65, 1.72, 6.20, 0.28, "WHAT WE FOUND IN NOTEBOOK 01", FONT_SANS, 9.5, bold=True, color=MUTED)
    _add_textbox(slide, 7.65, 1.72, 5.00, 0.28, "HOW IT CHANGED OUR DESIGN", FONT_SANS, 9.5, bold=True, color=NAVY)
    _add_line(slide, 0.65, 2.02, 12.03, height=0.014, color=RULE)

    for idx, (num, heading, evidence, action) in enumerate(rows):
        y = 2.22 + idx * 1.38
        if idx > 0:
            _add_line(slide, 0.65, y - 0.18, 12.03, height=0.010, color=RULE)

        # Left: Finding
        _add_textbox(slide, 0.65, y, 0.58, 0.45, num, FONT_SERIF, 22.0, bold=True, color=NAVY_SOFT)
        _add_textbox(slide, 1.30, y + 0.02, 5.45, 0.34, heading, FONT_SANS, 15.0, bold=True, color=NAVY)
        _add_textbox(slide, 1.30, y + 0.40, 5.45, 0.68, evidence, FONT_SANS, 12.5, color=INK, line_spacing=1.22)

        # Center clean arrow
        _add_textbox(slide, 6.88, y + 0.24, 0.60, 0.45, "→", FONT_SANS, 22.0, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

        # Right: Design Consequence
        _add_rect(slide, 7.62, y + 0.06, 5.06, 0.94, fill_color=TINT_BG)
        _add_rect(slide, 7.62, y + 0.06, 0.06, 0.94, fill_color=NAVY)
        _add_textbox(slide, 7.82, y + 0.20, 4.76, 0.72, action, FONT_SANS, 13.0, bold=True, color=NAVY, line_spacing=1.24)

    # Compact metadata footnote
    _add_textbox(
        slide,
        0.65,
        6.40,
        12.03,
        0.42,
        text="Metadata hygiene also resolved 7 train duplicates, bypassed a corrupt num_words column (2,611 logged on 152w essay), and flagged 368 PII-tagged essays for auditing.",
        font_name=FONT_SANS,
        font_size=11.0,
        color=MUTED,
    )

    _set_notes(
        slide,
        "Timing: ~1:30.\n"
        "Starting with Stage 1 — our train-only audit in Notebook 01 while test.csv stayed completely sealed. "
        "Three findings directly shaped every decision that followed. First, despite the paper claiming a 75% "
        "English spelling filter, the raw pool leaked single-character rows, keyboard smash, and 323-word Spanish "
        "essays — so we built explicit guardrails into our demo. Second, unidimensional MFRM pruned 27% of essays "
        "including 100%-agreed spiky essays while leaving a 0.79-point rater harshness gap unadjusted — so we "
        "planned an out-of-sample test of whether human rater harshness predicts LLM residuals. Third, Grammar has "
        "only 34 rubric words and the highest QWK only because its score variance is 1.39x wider than Vocabulary, "
        "while predicting a constant 3.0 matches human MAE — motivating H2 and reporting QWK, MAE, and Pearson r.",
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

    # Clean 3-column architectural flow (Step 1 -> Step 2 -> Step 3)
    pillars = [
        (
            "01",
            "Guardrails First",
            "From Stage 1 Audit",
            NAVY,
            [
                ("Input Hygiene:", "Blocks <10w, non-Latin, Spanish & smash."),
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
                ("Any Input:", "Paste, upload .txt, or pick random train."),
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

    # Clean bottom launch bar
    _add_line(slide, 0.65, 6.08, 12.03, height=0.014, color=RULE)
    _add_textbox(
        slide,
        0.65,
        6.22,
        12.03,
        0.48,
        text="Launch:  uv run streamlit run demo/app.py   ·   Reuses model/scorer.py & rubric/ellipse_rubric.json directly (zero duplicated logic).",
        font_name=FONT_SANS,
        font_size=12.0,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
    )

    _set_notes(
        slide,
        "Timing: ~1:00.\n"
        "Stage 5 turns every discovery into our live interview app. Stage 1's leaky filter became our input "
        "guardrails; Stage 3's harshness discovery became an optional +0.72 calibration reference toggle in Tab 1 "
        "alongside inline highlighted verbatim quotes; and Stage 4's perturbation test became Tab 2 — an interactive "
        "Original vs. Modified Diff Lab with token-exact diffs and a live Target vs. Spillover chart, ready for "
        "whatever essays you hand me in the next five minutes.",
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

    # Left 44%: Ultra-crisp 4 Limitations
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
            ("3. Pretraining Risk:", "test.csv is sealed, but train.csv was on Kaggle (2022)."),
            ("4. Corpus Scope:", "Grade 8–12 ELLs only; spiky essays MFRM-pruned."),
        ],
        font_size=12.5,
        space_after=11.0,
        lead_color=NAVY,
        bullet_char="",
    )

    # Right 52%: Clean 2x2 Next Experiment Design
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
            ("Factors:", "Prompt (Full vs. Shuffled) × Calibration (Zero-Shot vs. 3-Shot train.csv anchors at 1.5, 3.0, 4.5 + affine fit [3, 6])."),
            ("Replication:", "Run across Gemini + open-weight Qwen / Llama."),
            ("Prediction:", "Removes −0.72 bias, restores Full > Shuffled on raw QWK, keeps ICC 0.874 & 3.36× selectivity."),
        ],
        font_size=12.0,
        space_after=8.0,
    )

    # Bottom crisp 1-sentence conclusion + compact references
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
        text="References:  [1] Mizumoto & Eguchi (2023) · [2] Naismith et al. (2023) · [3] Yancey et al. (2023) · [4] Zheng et al. (2023) · [5] Bannò et al. (2024) · [6] Hashemi et al. (2024) · [7] Crossley et al. (2023) · [8] Landis & Koch (1977) · [9] Wright & Linacre (1994).\nOffline Reproduction: uv run python reproduce.py (~11s)  |  Switching now to Live Demo & Q&A.",
        font_name=FONT_SANS,
        font_size=9.5,
        color=MUTED,
        line_spacing=1.30,
    )

    _set_notes(
        slide,
        "Timing: ~1:30 (Total talk: ~14:30-15:00).\n"
        "To close cleanly: we note four clear limitations — N=200 subset variance, single model family, 2022 Kaggle "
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
