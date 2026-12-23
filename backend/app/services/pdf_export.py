"""Render an optimized resume as a single-column, text-based PDF.

Single column, real text and plain section headings keep the file readable by
applicant tracking systems. Core PDF fonts only cover Latin-1, so characters
outside it are replaced (smart punctuation is mapped to plain ASCII first).
"""

from dataclasses import dataclass

from fpdf import FPDF

from app.services.skills_taxonomy import CASE_SENSITIVE_SKILLS, SKILL_CATEGORY, SKILLS

PAGE_FORMAT = "A4"
BULLET_INDENT = 4.0
DATE_GAP = 3.0
HEADING_KEEP_TOGETHER = 28.0

PUNCTUATION = {
    "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u2010": "-", "\u2011": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2026": "...", "\u2022": "-", "\u25cf": "-", "\u25aa": "-", "\u00a0": " ",
    "\u2192": "->", "\u200b": "",
}


@dataclass(frozen=True)
class Style:
    font: str
    name_size: float
    center_name: bool
    accent: tuple[int, int, int]
    heading_size: float
    heading_rule: str  # "below" | "above"
    body_size: float
    line_height: float
    margin: float
    section_gap: float
    skills_separator: str


STYLES: dict[str, Style] = {
    "classic": Style("Times", 20, True, (0, 0, 0), 11.5, "below", 10.5, 4.8, 18, 4.5, ", "),
    "modern": Style("Helvetica", 21, False, (67, 56, 202), 10.5, "below", 9.8, 4.6, 16, 5, ", "),
    "professional": Style("Helvetica", 18, False, (30, 41, 59), 10, "above", 9.6, 4.5, 15, 4, ", "),
}


def clean(text: str | None) -> str:
    if not text:
        return ""
    for source, target in PUNCTUATION.items():
        text = text.replace(source, target)
    return text.encode("latin-1", "replace").decode("latin-1").strip()


def _build_aliases() -> dict[str, str]:
    aliases = {name.lower(): name for name in SKILL_CATEGORY}
    for table in (SKILLS, CASE_SENSITIVE_SKILLS):
        for canonical, forms in table.items():
            aliases.update({form.lower(): canonical for form in forms})
    return aliases


ALIASES = _build_aliases()


def _category_of(skill: str) -> str:
    canonical = ALIASES.get(skill.lower())
    return SKILL_CATEGORY.get(canonical, "Other") if canonical else "Other"


def _group_skills(skills: list[str]) -> list[tuple[str, list[str]]]:
    groups: dict[str, list[str]] = {}
    for skill in skills:
        groups.setdefault(_category_of(skill), []).append(skill)
    ordered = [(name, items) for name, items in groups.items() if name != "Other"]
    if "Other" in groups:
        ordered.append(("Other", groups["Other"]))
    return ordered


class _Renderer:
    def __init__(self, content: dict, style: Style) -> None:
        self.content = content
        self.style = style
        self.pdf = FPDF(format=PAGE_FORMAT, unit="mm")
        self.pdf.set_margins(style.margin, style.margin, style.margin)
        self.pdf.set_auto_page_break(True, margin=style.margin)
        name = clean(content["header"].get("name")) or "Resume"
        self.pdf.set_title(f"{name} - Resume")
        self.pdf.set_author(name)
        self.pdf.add_page()

    def font(self, weight: str = "", size: float | None = None) -> None:
        self.pdf.set_font(self.style.font, weight, size or self.style.body_size)

    def color(self, rgb: tuple[int, int, int]) -> None:
        self.pdf.set_text_color(*rgb)

    def line(self, rgb: tuple[int, int, int], width: float = 0.3) -> None:
        y = self.pdf.get_y()
        self.pdf.set_draw_color(*rgb)
        self.pdf.set_line_width(width)
        self.pdf.line(self.pdf.l_margin, y, self.pdf.w - self.pdf.r_margin, y)

    def header(self) -> None:
        header = self.content["header"]
        style, pdf = self.style, self.pdf
        name = clean(header.get("name"))
        align = "C" if style.center_name else "L"
        if name:
            self.font("B", style.name_size)
            self.color(style.accent)
            pdf.cell(0, style.name_size * 0.5, name, align=align, new_x="LMARGIN", new_y="NEXT")
        contact = [clean(header.get("email")), clean(header.get("phone"))]
        contact += [clean(link) for link in header.get("links", [])]
        contact_line = "  |  ".join(part for part in contact if part)
        if contact_line:
            self.font("", style.body_size - 0.4)
            self.color((60, 60, 60))
            pdf.multi_cell(0, style.line_height, contact_line, align=align,
                           new_x="LMARGIN", new_y="NEXT")
        self.color((0, 0, 0))

    def heading(self, title: str) -> None:
        style, pdf = self.style, self.pdf
        if pdf.get_y() > pdf.h - pdf.b_margin - HEADING_KEEP_TOGETHER:
            pdf.add_page()
        pdf.ln(style.section_gap)
        if style.heading_rule == "above":
            self.line((148, 163, 184), 0.4)
            pdf.ln(1.2)
        self.font("B", style.heading_size)
        self.color(style.accent)
        pdf.cell(0, style.line_height + 0.6, title.upper(), new_x="LMARGIN", new_y="NEXT")
        if style.heading_rule == "below":
            self.line(style.accent if self.style.font == "Helvetica" else (0, 0, 0), 0.35)
        pdf.ln(1.2)
        self.color((0, 0, 0))
        self.font()

    def paragraph(self, text: str) -> None:
        self.font()
        self.pdf.multi_cell(0, self.style.line_height, clean(text), align="L",
                            new_x="LMARGIN", new_y="NEXT")

    def entry_header(self, bold: str, regular: str, right: str) -> None:
        pdf, style = self.pdf, self.style
        if pdf.get_y() > pdf.h - pdf.b_margin - style.line_height * 3:
            pdf.add_page()
        left_bold, left_regular, right = clean(bold), clean(regular), clean(right)

        self.font("B")
        bold_width = pdf.get_string_width(left_bold)
        self.font("")
        regular_text = f" - {left_regular}" if left_regular and left_bold else left_regular
        regular_width = pdf.get_string_width(regular_text)
        right_width = pdf.get_string_width(right) if right else 0
        available = pdf.epw - right_width - DATE_GAP

        if bold_width + regular_width <= available:
            self.font("B")
            pdf.cell(bold_width + 0.5, style.line_height, left_bold)
            self.font("")
            pdf.cell(available - bold_width, style.line_height, regular_text)
            pdf.cell(0, style.line_height, right, align="R", new_x="LMARGIN", new_y="NEXT")
            return

        self.font("B")
        pdf.multi_cell(0, style.line_height, left_bold, align="L", new_x="LMARGIN", new_y="NEXT")
        self.font("")
        detail = " | ".join(part for part in (left_regular, right) if part)
        if detail:
            pdf.multi_cell(0, style.line_height, detail, align="L", new_x="LMARGIN", new_y="NEXT")

    def bullets(self, bullets: list[dict]) -> None:
        pdf, style = self.pdf, self.style
        self.font()
        for bullet in bullets:
            text = clean(bullet["text"])
            if not text:
                continue
            if pdf.get_y() > pdf.h - pdf.b_margin - style.line_height * 2:
                pdf.add_page()
            pdf.set_x(pdf.l_margin + 1.5)
            pdf.cell(BULLET_INDENT, style.line_height, "-")
            pdf.multi_cell(pdf.epw - 1.5 - BULLET_INDENT, style.line_height, text, align="L",
                           new_x="LMARGIN", new_y="NEXT")

    def skills(self, skills: list[str]) -> None:
        pdf, style = self.pdf, self.style
        for group, items in _group_skills([clean(s) for s in skills if clean(s)]):
            if pdf.get_y() > pdf.h - pdf.b_margin - style.line_height * 2:
                pdf.add_page()
            label = f"{group}: "
            self.font("B")
            label_width = pdf.get_string_width(label) + 0.5
            pdf.cell(label_width, style.line_height, label)
            self.font("")
            pdf.multi_cell(pdf.epw - label_width, style.line_height,
                           style.skills_separator.join(items), align="L",
                           new_x="LMARGIN", new_y="NEXT")

    def render(self) -> bytes:
        content = self.content
        self.header()

        if content["summary"]:
            self.heading("Summary")
            self.paragraph(content["summary"])
        if content["skills"]:
            self.heading("Skills")
            self.skills(content["skills"])
        if content["experience"]:
            self.heading("Experience")
            for entry in content["experience"]:
                self.entry_header(entry["title"], entry["organization"], entry["dates"])
                self.bullets(entry["bullets"])
                self.pdf.ln(1.5)
        if content["projects"]:
            self.heading("Projects")
            for entry in content["projects"]:
                self.entry_header(entry["name"], entry["technologies"], "")
                self.bullets(entry["bullets"])
                self.pdf.ln(1.5)
        if content["education"]:
            self.heading("Education")
            for entry in content["education"]:
                self.entry_header(entry["degree"], entry["institution"], entry["dates"])
                if entry["details"]:
                    self.paragraph(entry["details"])
                self.pdf.ln(1.5)
        if content["certifications"]:
            self.heading("Certifications")
            self.bullets([{"text": item} for item in content["certifications"]])

        return bytes(self.pdf.output())


def render_pdf(content: dict, template: str) -> bytes:
    return _Renderer(content, STYLES[template]).render()
