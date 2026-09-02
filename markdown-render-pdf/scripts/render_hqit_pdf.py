#!/usr/bin/env python3
"""Render Chinese/English Markdown to A4 PDF with HQIT header, footer, copyright."""

from __future__ import annotations

import argparse
import html as html_lib
import re
import subprocess
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

import markdown
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SKILL_ROOT = Path(__file__).resolve().parents[1]

FONT_CN = "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"
FONT_LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_LATIN_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

SLATE = HexColor("#334155")
MUTED = HexColor("#64748b")
RULE = HexColor("#cbd5e1")
ROW_ALT = HexColor("#f8fafc")


@dataclass(frozen=True)
class Theme:
    name: str
    primary: HexColor
    accent: HexColor
    logo: Path
    company: str
    copyright: str
    logo_size: float


THEMES = {
    "hqit": Theme(
        name="hqit",
        primary=HexColor("#1e3a5f"),
        accent=HexColor("#b91c1c"),
        logo=SKILL_ROOT / "assets" / "logo.png",
        company="HQIT",
        copyright="© 2026 HQIT  保留所有权利",
        logo_size=16,
    ),
    "ecnu": Theme(
        name="ecnu",
        primary=HexColor("#B70031"),
        accent=HexColor("#8B0024"),
        logo=SKILL_ROOT / "assets" / "ecnu_logo.png",
        company="华东师范大学",
        copyright="© 2026 华东师范大学  保留所有权利",
        logo_size=20,
    ),
}

MARGIN_X = 16 * mm
HEADER_Y = 16 * mm
FOOTER_Y = 14 * mm

_FONTS_READY = False


@dataclass
class RenderConfig:
    markdown_path: Path
    pdf_path: Path
    title: str
    version: str = ""
    company: str = "HQIT"
    copyright: str = "© 2026 HQIT  保留所有权利"
    footer_center: str = "内部评审文件"
    logo_path: Path | None = None
    author: str = "HQIT"
    subject: str = ""
    primary: HexColor = HexColor("#1e3a5f")
    accent: HexColor = HexColor("#b91c1c")
    logo_size: float = 16


def register_font() -> str:
    global _FONTS_READY
    if not _FONTS_READY:
        pdfmetrics.registerFont(TTFont("CN", FONT_CN))
        pdfmetrics.registerFont(TTFont("Latin", FONT_LATIN))
        pdfmetrics.registerFont(TTFont("LatinBold", FONT_LATIN_BOLD))
        _FONTS_READY = True
    return "CN"


def _is_cjk_char(ch: str) -> bool:
    o = ord(ch)
    return (
        0x2E80 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
        or 0x3000 <= o <= 0x303F
        or 0xFF00 <= o <= 0xFFEF
    )


def wrap_latin(s: str) -> str:
    """Droid fallback has CJK but no ASCII; wrap Latin/digit runs in Liberation."""
    out: list[str] = []
    buf: list[str] = []
    mode: str | None = None

    def flush() -> None:
        nonlocal buf, mode
        if not buf:
            return
        text = "".join(buf)
        buf = []
        if mode == "latin":
            out.append(f'<font name="Latin">{text}</font>')
        else:
            out.append(text)
        mode = None

    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "<":
            flush()
            j = s.find(">", i)
            out.append(s[i:] if j < 0 else s[i : j + 1])
            i = n if j < 0 else j + 1
            continue
        if ch == "&":
            flush()
            j = s.find(";", i)
            out.append(s[i:] if j < 0 else s[i : j + 1])
            i = n if j < 0 else j + 1
            continue
        if ch.isspace() and buf:
            buf.append(ch)
            i += 1
            continue
        latin = not _is_cjk_char(ch)
        want = "latin" if latin else "cjk"
        if mode is None:
            mode = want
        elif mode != want:
            flush()
            mode = want
        buf.append(ch)
        i += 1
    flush()
    return "".join(out)


def split_runs(text: str) -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []
    buf: list[str] = []
    mode: str | None = None

    def flush() -> None:
        nonlocal buf, mode
        if buf:
            runs.append((mode or "cjk", "".join(buf)))
            buf = []
            mode = None

    for ch in text:
        if ch.isspace() and buf:
            buf.append(ch)
            continue
        want = "cjk" if _is_cjk_char(ch) else "latin"
        if mode is None:
            mode = want
        elif mode != want:
            flush()
            mode = want
        buf.append(ch)
    flush()
    return runs


def draw_mixed(c, x, y, text, size, color, align="left", bold_latin=False) -> None:
    runs = split_runs(text)
    widths = []
    fonts = []
    for kind, t in runs:
        if kind == "latin":
            font = "LatinBold" if bold_latin else "Latin"
        else:
            font = "CN"
        fonts.append(font)
        widths.append(c.stringWidth(t, font, size))
    total = sum(widths)
    if align == "right":
        x -= total
    elif align == "center":
        x -= total / 2.0
    c.setFillColor(color)
    for (kind, t), font, w in zip(runs, fonts, widths):
        c.setFont(font, size)
        c.drawString(x, y, t)
        x += w


def make_chrome_drawer(cfg: RenderConfig):
    logo = cfg.logo_path
    header_right = cfg.title if not cfg.version else f"{cfg.title}  {cfg.version}"

    def draw_chrome(c, page_count: int) -> None:
        page_w, page_h = A4
        c.saveState()
        top = page_h - HEADER_Y
        c.setStrokeColor(cfg.primary)
        c.setLineWidth(1.15)
        c.line(MARGIN_X, top, page_w - MARGIN_X, top)
        c.setStrokeColor(cfg.accent)
        c.setLineWidth(2.2)
        c.line(MARGIN_X, top, MARGIN_X + 18 * mm, top)

        logo_h = cfg.logo_size
        logo_w = cfg.logo_size
        if logo and Path(logo).exists():
            c.drawImage(
                str(logo),
                MARGIN_X,
                top + 2.5,
                width=logo_w,
                height=logo_h,
                mask="auto",
                preserveAspectRatio=True,
                anchor="c",
            )
        draw_mixed(c, MARGIN_X + logo_w + 5, top + 7, cfg.company, 10, cfg.primary, bold_latin=True)
        draw_mixed(c, page_w - MARGIN_X, top + 7.5, header_right, 8.5, MUTED, align="right")

        bottom = FOOTER_Y
        c.setStrokeColor(RULE)
        c.setLineWidth(0.6)
        c.line(MARGIN_X, bottom + 9, page_w - MARGIN_X, bottom + 9)
        draw_mixed(c, MARGIN_X, bottom, cfg.copyright, 8, MUTED)
        draw_mixed(c, page_w / 2, bottom, cfg.footer_center, 8, MUTED, align="center")
        draw_mixed(
            c,
            page_w - MARGIN_X,
            bottom,
            f"第 {c.getPageNumber()} 页 / 共 {page_count} 页",
            8,
            MUTED,
            align="right",
        )
        c.restoreState()

    return draw_chrome


def md_to_html(text: str) -> str:
    return markdown.markdown(
        text,
        extensions=["tables", "sane_lists", "fenced_code"],
        output_format="html",
    )


def inline_to_rl(s: str) -> str:
    s = html_lib.unescape(s)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return wrap_latin(s)


def cell_plain(cell) -> str:
    raw = getattr(cell, "text", "") or ""
    raw = re.sub(r"<[^>]+>", "", raw)
    return html_lib.unescape(raw).replace("\xa0", " ").strip()


def text_weight(s: str) -> float:
    w = 0.0
    for ch in s:
        if ch.isspace():
            continue
        w += 1.85 if _is_cjk_char(ch) else 1.0
    return w


def fit_col_widths(data, avail: float) -> list[float]:
    """Full page width; column shares follow content, then clamp and renormalize."""
    cols = max(len(r) for r in data)
    scores = [0.0] * cols
    for r, row in enumerate(data):
        for i, cell in enumerate(row):
            w = text_weight(cell_plain(cell))
            if r == 0:
                w *= 1.2
            scores[i] = max(scores[i], min(w, 96))
    scores = [max(s, 6.0) for s in scores]
    n = cols
    min_frac = 0.10 if n <= 3 else (0.08 if n <= 5 else 0.06)
    max_frac = 0.72 if n <= 2 else (0.48 if n <= 4 else (0.36 if n <= 5 else 0.30))

    def normalize(vals: list[float]) -> list[float]:
        total = sum(vals) or 1.0
        return [avail * (v / total) for v in vals]

    widths = normalize(scores)
    for _ in range(8):
        lo, hi = avail * min_frac, avail * max_frac
        clamped = [min(hi, max(lo, w)) for w in widths]
        leftover = avail - sum(clamped)
        free = [i for i, w in enumerate(clamped) if lo < w < hi]
        if abs(leftover) < 0.5 or not free:
            widths = clamped
            break
        bump = leftover / len(free)
        for i in free:
            clamped[i] += bump
        widths = clamped
    widths[-1] += avail - sum(widths)
    return widths


class FlowBuilder(HTMLParser):
    def __init__(self, styles, content_width, base_dir: Path, primary: HexColor):
        super().__init__(convert_charrefs=True)
        self.styles = styles
        self.content_width = content_width
        self.base_dir = base_dir
        self.primary = primary
        self.story = []
        self._stack = []
        self._buf = []
        self._list_items = []
        self._list_kind = None
        self._table = None
        self._row = None
        self._cell_buf = []
        self._in_cell = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4", "h5", "p", "li", "blockquote", "td", "th", "pre", "code"):
            if tag in ("td", "th"):
                self._in_cell = True
                self._cell_buf = []
            else:
                self._stack.append(tag)
                self._buf = []
        elif tag == "ul":
            self._list_kind = "ul"
            self._list_items = []
        elif tag == "ol":
            self._list_kind = "ol"
            self._list_items = []
        elif tag == "table":
            self._table = []
        elif tag == "tr":
            self._row = []
        elif tag in ("strong", "b"):
            self._emit_mark("<b>")
        elif tag in ("em", "i"):
            self._emit_mark("<i>")
        elif tag == "a":
            pass
        elif tag == "br":
            self._emit_mark("<br/>")
        elif tag == "hr":
            self.story.append(Spacer(1, 4))
            self.story.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceAfter=8))
        elif tag == "img":
            self._add_image(attrs.get("src", ""), attrs.get("alt", ""))
        elif tag in ("thead", "tbody", "html", "body"):
            return

    def handle_endtag(self, tag):
        if tag in ("strong", "b"):
            self._emit_mark("</b>")
        elif tag in ("em", "i"):
            self._emit_mark("</i>")
        elif tag in ("td", "th"):
            text = "".join(self._cell_buf).strip()
            style = self.styles["th"] if tag == "th" else self.styles["td"]
            self._row.append(Paragraph(text or "&nbsp;", style))
            self._in_cell = False
        elif tag == "tr":
            if self._row is not None:
                self._table.append(self._row)
            self._row = None
        elif tag == "table":
            self._flush_table()
        elif tag in ("ul", "ol"):
            self._flush_list()
        elif tag in ("h1", "h2", "h3", "h4", "h5", "p", "blockquote", "pre"):
            self._flush_block(tag)
        elif tag == "li":
            text = "".join(self._buf).strip()
            self._list_items.append(text)
            self._buf = []
            if self._stack and self._stack[-1] == "li":
                self._stack.pop()

    def handle_data(self, data):
        if self._in_cell:
            self._cell_buf.append(inline_to_rl(data))
        elif self._stack:
            self._buf.append(inline_to_rl(data))

    def _emit_mark(self, mark: str):
        if self._in_cell:
            self._cell_buf.append(mark)
        else:
            self._buf.append(mark)

    def _flush_block(self, tag: str):
        text = "".join(self._buf).strip()
        self._buf = []
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()
        if not text:
            return
        key = {
            "h1": "h1",
            "h2": "h2",
            "h3": "h3",
            "h4": "h4",
            "h5": "h4",
            "blockquote": "quote",
            "pre": "body",
        }.get(tag, "body")
        para = Paragraph(text, self.styles[key])
        if tag == "h2":
            self.story.append(Spacer(1, 8))
        self.story.append(para)
        if tag == "h1":
            self.story.append(Spacer(1, 4))
            self.story.append(HRFlowable(width="100%", thickness=1.2, color=self.primary, spaceAfter=10))

    def _flush_list(self):
        ordered = self._list_kind == "ol"
        n = 0
        for raw in self._list_items:
            if not raw:
                continue
            n += 1
            marker = wrap_latin(f"{n}. " if ordered else "• ")
            self.story.append(Paragraph(marker + raw, self.styles["li"]))
        if n:
            self.story.append(Spacer(1, 6))
        self._list_items = []
        self._list_kind = None

    def _flush_table(self):
        data = self._table or []
        self._table = None
        if not data:
            return
        cols = max(len(r) for r in data)
        for row in data:
            while len(row) < cols:
                row.append(Paragraph("&nbsp;", self.styles["td"]))
        widths = fit_col_widths(data, self.content_width)
        cell_size = 7.8 if cols >= 6 else 9
        pad = 5 if cols >= 6 else 7
        tbl = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.primary),
                    ("TEXTCOLOR", (0, 0), (-1, 0), white),
                    ("FONTNAME", (0, 0), (-1, -1), "CN"),
                    ("FONTSIZE", (0, 0), (-1, -1), cell_size),
                    ("LEADING", (0, 0), (-1, -1), cell_size + 4.5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (0, 0), (-1, 0), "LEFT"),
                    ("LEFTPADDING", (0, 0), (-1, -1), pad),
                    ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                    ("TOPPADDING", (0, 0), (-1, -1), pad),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
                    ("GRID", (0, 0), (-1, -1), 0.4, RULE),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, ROW_ALT]),
                ]
            )
        )
        self.story.append(Spacer(1, 4))
        self.story.append(tbl)
        self.story.append(Spacer(1, 10))

    def _add_image(self, src: str, alt: str):
        path = Path(src)
        if not path.is_absolute():
            path = (self.base_dir / src).resolve()
        if not path.exists():
            self.story.append(Paragraph(inline_to_rl(alt or src), self.styles["caption"]))
            return
        max_w = self.content_width
        max_h = 145 * mm
        ir = ImageReader(str(path))
        iw, ih = ir.getSize()
        scale = min(max_w / iw, max_h / ih, 1.0)
        img = Image(str(path), width=iw * scale, height=ih * scale)
        img.hAlign = "CENTER"
        block = [Spacer(1, 6), img]
        if alt:
            block.append(Paragraph(inline_to_rl(alt), self.styles["caption"]))
        block.append(Spacer(1, 8))
        self.story.append(KeepTogether(block))


def build_styles(primary: HexColor, prefix: str = "t"):
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle(
            f"{prefix}_H1", parent=base["Title"], fontName="CN", fontSize=20, leading=28,
            textColor=primary, spaceAfter=6, alignment=TA_CENTER,
        ),
        "h2": ParagraphStyle(
            f"{prefix}_H2", parent=base["Heading1"], fontName="CN", fontSize=14, leading=22,
            textColor=primary, spaceBefore=12, spaceAfter=8, borderPadding=0,
        ),
        "h3": ParagraphStyle(
            f"{prefix}_H3", parent=base["Heading2"], fontName="CN", fontSize=12, leading=18,
            textColor=SLATE, spaceBefore=10, spaceAfter=6,
        ),
        "h4": ParagraphStyle(
            f"{prefix}_H4", parent=base["Heading3"], fontName="CN", fontSize=11.5, leading=17,
            textColor=primary, spaceBefore=10, spaceAfter=4,
        ),
        "body": ParagraphStyle(
            f"{prefix}_Body", parent=base["BodyText"], fontName="CN", fontSize=10.5, leading=18,
            textColor=SLATE, spaceAfter=8, alignment=TA_JUSTIFY,
        ),
        "li": ParagraphStyle(
            f"{prefix}_Li", parent=base["BodyText"], fontName="CN", fontSize=10.5, leading=17,
            textColor=SLATE, leftIndent=16, spaceBefore=1, spaceAfter=5,
        ),
        "quote": ParagraphStyle(
            f"{prefix}_Quote", parent=base["BodyText"], fontName="CN", fontSize=10.5, leading=18,
            textColor=SLATE, leftIndent=10, borderColor=primary, borderPadding=8,
            backColor=HexColor("#f1f5f9"), spaceAfter=10,
        ),
        "caption": ParagraphStyle(
            f"{prefix}_Cap", parent=base["BodyText"], fontName="CN", fontSize=9, leading=13,
            textColor=MUTED, alignment=TA_CENTER, spaceBefore=4, spaceAfter=4,
        ),
        "th": ParagraphStyle(
            f"{prefix}_Th", parent=base["BodyText"], fontName="CN", fontSize=8.5, leading=13, textColor=white,
        ),
        "td": ParagraphStyle(
            f"{prefix}_Td", parent=base["BodyText"], fontName="CN", fontSize=8.5, leading=13.5, textColor=SLATE,
        ),
    }


def build_story(html: str, styles, width, base_dir: Path, primary: HexColor):
    builder = FlowBuilder(styles, width, base_dir, primary)
    builder.feed(f"<body>{html}</body>")
    builder.close()
    return builder.story


def _first_h1(md_text: str) -> str:
    for line in md_text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


_BRAND_ROW = re.compile(
    r"(?m)^(\|\s*)(编制单位|版权声明)(\s*\|\s*)([^|\n]*?)(\s*\|)\s*$"
)
_COPYRIGHT_HEADING = re.compile(r"(?m)^#{1,3}\s*版权声明\s*$")
_COPYRIGHT_SECTION = re.compile(
    r"(?ms)^(#{1,3}\s*版权声明\s*\n+)(.*?)(?=^#{1,3}\s|\Z)"
)
_COVER_HINT = re.compile(r"产品名称|文档性质|读者|编制单位")


def copyright_section_body(company: str, copyright: str) -> str:
    notice = re.sub(r"\s+", " ", copyright).strip().rstrip("。")
    return (
        f"本文档由 {company} 编制。版权所有 {notice}。\n\n"
        f"未经 {company} 事先书面许可，任何单位或个人不得复制、摘编、传播、公开陈列或以其他方式使用本文档全部或部分内容。"
        "评审、项目协作范围内的传阅除外。\n"
    )


def cover_copyright_cell(copyright: str) -> str:
    notice = re.sub(r"\s+", " ", copyright).strip().rstrip("。")
    return f"{notice}。未经书面许可，不得复制、传播或对外发布。"


def _first_table_span(lines: list[str]) -> tuple[int, int] | None:
    for i, line in enumerate(lines):
        if line.lstrip().startswith("|"):
            j = i
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
            return i, j
    return None


def _ensure_cover_brand_rows(text: str, company: str, copyright: str) -> str:
    has_org = bool(re.search(r"(?m)^\|\s*编制单位\s*\|", text))
    has_copy = bool(re.search(r"(?m)^\|\s*版权声明\s*\|", text))
    if has_org and has_copy:
        return text
    lines = text.splitlines(keepends=True)
    span = _first_table_span(lines)
    if span is None:
        return text
    start, end = span
    blob = "".join(lines[start:end])
    if not _COVER_HINT.search(blob):
        return text
    insert: list[str] = []
    if not has_org:
        insert.append(f"| 编制单位 | {company} |\n")
    if not has_copy:
        insert.append(f"| 版权声明 | {cover_copyright_cell(copyright)} |\n")
    lines[end:end] = insert
    return "".join(lines)


def _ensure_copyright_section(text: str, company: str, copyright: str) -> str:
    if _COPYRIGHT_HEADING.search(text):
        return text
    block = "\n\n---\n\n## 版权声明\n\n" + copyright_section_body(company, copyright)
    return text.rstrip() + block + "\n"


def apply_theme_branding(text: str, company: str, copyright: str) -> str:
    """Align cover 编制单位/版权声明 and the 版权声明 section with chrome.

    Missing slots are inserted (HQIT and ECNU alike). Source Markdown is not
    written back. Other unit-name mentions stay as-is.
    """
    text = _ensure_cover_brand_rows(text, company, copyright)
    text = _ensure_copyright_section(text, company, copyright)

    def row_repl(m: re.Match[str]) -> str:
        label = m.group(2)
        value = company if label == "编制单位" else cover_copyright_cell(copyright)
        return f"{m.group(1)}{label}{m.group(3)}{value}{m.group(5)}"

    text = _BRAND_ROW.sub(row_repl, text)

    def sec_repl(m: re.Match[str]) -> str:
        return m.group(1) + copyright_section_body(company, copyright)

    return _COPYRIGHT_SECTION.sub(sec_repl, text, count=1)


def render(
    markdown_path: str | Path,
    pdf_path: str | Path | None = None,
    title: str = "",
    version: str = "",
    company: str | None = None,
    copyright: str | None = None,
    footer_center: str = "内部评审文件",
    logo_path: str | Path | None = None,
    subject: str = "",
    theme: str = "hqit",
    brand_body: bool = True,
) -> dict:
    preset = THEMES.get((theme or "hqit").lower())
    if preset is None:
        raise ValueError(f"unknown theme {theme!r}; expected hqit or ecnu")
    md = Path(markdown_path).expanduser().resolve()
    if not md.exists():
        raise FileNotFoundError(f"markdown not found: {md}")
    out = Path(pdf_path).expanduser().resolve() if pdf_path else md.with_suffix(".pdf")
    text = md.read_text(encoding="utf-8")
    company = company or preset.company
    copyright = copyright or preset.copyright
    if brand_body:
        text = apply_theme_branding(text, company, copyright)
    logo = Path(logo_path).expanduser().resolve() if logo_path else preset.logo
    cfg = RenderConfig(
        markdown_path=md,
        pdf_path=out,
        title=title or _first_h1(text) or md.stem,
        version=version,
        company=company,
        copyright=copyright,
        footer_center=footer_center or "内部评审文件",
        logo_path=logo,
        author=company,
        subject=subject or f"{title or md.stem} {version}".strip(),
        primary=preset.primary,
        accent=preset.accent,
        logo_size=preset.logo_size,
    )
    register_font()
    html = md_to_html(text)
    page_w, _page_h = A4
    content_w = page_w - 2 * MARGIN_X
    story = build_story(
        html,
        build_styles(cfg.primary, prefix=preset.name),
        content_w,
        md.parent,
        cfg.primary,
    )
    draw_chrome = make_chrome_drawer(cfg)

    doc = SimpleDocTemplate(
        str(cfg.pdf_path),
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=26 * mm,
        bottomMargin=22 * mm,
        title=cfg.title,
        author=cfg.author,
        subject=cfg.subject,
        creator=cfg.company,
    )
    from reportlab.pdfgen import canvas as canvas_mod

    class Numbered(canvas_mod.Canvas):
        def __init__(self, *a, **k):
            canvas_mod.Canvas.__init__(self, *a, **k)
            self._saved_page_states = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            n = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                draw_chrome(self, n)
                canvas_mod.Canvas.showPage(self)
            canvas_mod.Canvas.save(self)

    cfg.pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story, canvasmaker=Numbered)
    info = inspect_pdf(cfg.pdf_path)
    info["pdf_path"] = str(cfg.pdf_path)
    info["title"] = cfg.title
    info["theme"] = preset.name
    return info


def inspect_pdf(pdf_path: str | Path) -> dict:
    path = Path(pdf_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"pdf not found: {path}")

    def _run(cmd: list[str]) -> str:
        try:
            return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)
        except (FileNotFoundError, subprocess.CalledProcessError) as exc:
            return str(exc)

    info_txt = _run(["pdfinfo", str(path)])
    pages = 0
    for line in info_txt.splitlines():
        if line.lower().startswith("pages:"):
            try:
                pages = int(line.split(":", 1)[1].strip())
            except ValueError:
                pass
    fonts = _run(["pdffonts", str(path)])
    first = _run(["pdftotext", "-layout", "-f", "1", "-l", "1", str(path), "-"])
    last_args = ["pdftotext", "-layout", str(path), "-"]
    if pages:
        last_args = ["pdftotext", "-layout", "-f", str(pages), "-l", str(pages), str(path), "-"]
    last = _run(last_args)
    return {
        "pdf_path": str(path),
        "pages": pages,
        "pdfinfo": info_txt.strip(),
        "fonts": fonts.strip(),
        "first_page_text": first[:2500],
        "last_page_text": last[:1500],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Render branded A4 PDF from Markdown (HQIT navy or ECNU red)")
    p.add_argument("--markdown", required=True, help="Input .md path")
    p.add_argument("--pdf", default="", help="Output .pdf path (default: same stem)")
    p.add_argument("--title", default="", help="Header/title; default first H1")
    p.add_argument("--version", default="")
    p.add_argument("--theme", choices=sorted(THEMES), default="hqit")
    p.add_argument("--company", default="", help="Override theme company")
    p.add_argument("--copyright", default="", help="Override theme copyright")
    p.add_argument("--footer-center", default="内部评审文件")
    p.add_argument("--logo", default="", help="Override theme logo PNG")
    p.add_argument("--subject", default="")
    p.add_argument(
        "--no-brand-body",
        action="store_true",
        help="Keep Markdown 编制单位/版权声明 as-is; only theme header/footer",
    )
    args = p.parse_args(argv)
    result = render(
        markdown_path=args.markdown,
        pdf_path=args.pdf or None,
        title=args.title,
        version=args.version,
        company=args.company or None,
        copyright=args.copyright or None,
        footer_center=args.footer_center,
        logo_path=args.logo or None,
        subject=args.subject,
        theme=args.theme,
        brand_body=not args.no_brand_body,
    )
    print(f"wrote {result['pdf_path']} ({result['pages']} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
