"""Downloadable analysis report.

A single-column, text-based PDF built from a stored analysis. Every number comes
from the saved breakdown; nothing is recomputed or estimated here. Sections that
need data an older analysis does not have (insights, AI feedback) are skipped or
replaced with a short explanation.
"""

from datetime import date, datetime

from fpdf import FPDF
from fpdf.fonts import FontFace

from app.services.pdf_export import clean

MARGIN = 16.0
LINE = 5.0
SMALL = 8.5
BODY = 10.0
BAR_WIDTH = 85.0
BAR_HEIGHT = 3.6
SKILL_TABLE_LIMIT = 25
PASSAGES_SHOWN = 2
PASSAGE_CHARS = 300
RELATED_SHOWN = 6

INK = (30, 41, 59)
MUTED = (100, 116, 139)
ACCENT = (67, 56, 202)
TRACK = (226, 232, 240)
WHITE = (255, 255, 255)
HEADER_FILL = (241, 245, 249)
GOOD, WARN, BAD = (21, 128, 61), (180, 83, 9), (185, 28, 28)


def score_color(score: float) -> tuple[int, int, int]:
    if score >= 70:
        return GOOD
    return WARN if score >= 45 else BAD


def score_band(score: float) -> str:
    if score >= 70:
        return "Strong overlap"
    return "Partial overlap" if score >= 45 else "Limited overlap"


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{round(value * 100)}%"


def _weight_text(component: dict) -> str:
    nominal, used = component["nominal_weight"], component["weight_used"]
    if component["value"] is None:
        return f"{nominal} (not measured)"
    return str(nominal) if used == nominal else f"{nominal} (counts as {used:g})"


class _Report(FPDF):
    def footer(self) -> None:
        self.set_y(-11)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*MUTED)
        self.cell(
            0, 5, f"CareerLens analysis report  |  Page {self.page_no()} of {{nb}}",
            align="C",
        )


class _Builder:
    def __init__(self, analysis, resume_filename: str, generated_on: date) -> None:
        self.analysis = analysis
        self.breakdown: dict = analysis.breakdown
        self.insights: dict | None = self.breakdown.get("insights")
        self.recommendations: dict | None = analysis.recommendations
        self.resume_filename = resume_filename
        self.generated_on = generated_on

        pdf = _Report(format="A4", unit="mm")
        pdf.set_margins(MARGIN, MARGIN, MARGIN)
        pdf.set_auto_page_break(True, margin=16)
        pdf.alias_nb_pages()
        title = clean(analysis.job_title) or "Untitled role"
        pdf.set_title(f"CareerLens report - {title}")
        pdf.set_author("CareerLens")
        pdf.add_page()
        self.pdf = pdf

    # ---- primitives -------------------------------------------------------------------
    def text(self, text: str, *, size: float = BODY, style: str = "", color=INK, gap: float = 0) -> None:
        self.pdf.set_font("Helvetica", style, size)
        self.pdf.set_text_color(*color)
        self.pdf.multi_cell(0, LINE, clean(text), align="L", new_x="LMARGIN", new_y="NEXT")
        if gap:
            self.pdf.ln(gap)

    def heading(self, title: str) -> None:
        pdf = self.pdf
        if pdf.get_y() > pdf.h - 45:
            pdf.add_page()
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(*ACCENT)
        pdf.cell(0, 6, clean(title), new_x="LMARGIN", new_y="NEXT")
        y = pdf.get_y()
        pdf.set_draw_color(*ACCENT)
        pdf.set_line_width(0.3)
        pdf.line(MARGIN, y, pdf.w - MARGIN, y)
        pdf.ln(2)
        pdf.set_text_color(*INK)

    def bullets(self, items: list[str]) -> None:
        pdf = self.pdf
        pdf.set_font("Helvetica", "", BODY)
        pdf.set_text_color(*INK)
        for item in items:
            pdf.set_x(MARGIN + 2)
            pdf.cell(4, LINE, "-")
            pdf.multi_cell(pdf.epw - 6, LINE, clean(item), align="L", new_x="LMARGIN", new_y="NEXT")

    def bar(self, label: str, value: float | None, right: str, note: str = "") -> None:
        pdf = self.pdf
        if pdf.get_y() > pdf.h - 30:
            pdf.add_page()
        pdf.set_font("Helvetica", "B", BODY)
        pdf.set_text_color(*INK)
        pdf.cell(52, 6, clean(label))
        x, y = pdf.get_x(), pdf.get_y() + 1.2
        pdf.set_fill_color(*TRACK)
        pdf.rect(x, y, BAR_WIDTH, BAR_HEIGHT, style="F")
        if value is not None:
            pdf.set_fill_color(*score_color(value * 100))
            pdf.rect(x, y, max(BAR_WIDTH * min(value, 1.0), 0.6), BAR_HEIGHT, style="F")
        pdf.set_x(x + BAR_WIDTH + 3)
        pdf.set_font("Helvetica", "", BODY)
        pdf.cell(0, 6, clean(right), new_x="LMARGIN", new_y="NEXT")
        if note:
            self.text(note, size=SMALL, color=MUTED)

    def table(self, headings: list[str], rows: list[list[str]], widths: tuple[float, ...]) -> None:
        pdf = self.pdf
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*INK)
        pdf.set_fill_color(*WHITE)
        with pdf.table(
            col_widths=widths,
            text_align=("LEFT",) * len(widths),
            borders_layout="HORIZONTAL_LINES",
            line_height=5,
            cell_fill_color=WHITE,
            cell_fill_mode="ALL",
            headings_style=FontFace(emphasis="BOLD", color=MUTED, fill_color=HEADER_FILL),
        ) as table:
            head = table.row()
            for heading in headings:
                head.cell(clean(heading))
            for row in rows:
                body = table.row()
                for value in row:
                    body.cell(clean(value))

    # ---- sections ---------------------------------------------------------------------
    def title_block(self) -> None:
        pdf, analysis = self.pdf, self.analysis
        pdf.set_font("Helvetica", "B", 20)
        pdf.set_text_color(*ACCENT)
        pdf.cell(0, 9, "CareerLens analysis report", new_x="LMARGIN", new_y="NEXT")
        self.text(clean(analysis.job_title) or "Untitled role", size=14, style="B")
        created = analysis.created_at
        when = created.strftime("%B %d, %Y") if isinstance(created, datetime) else ""
        self.text(
            f"Resume: {self.resume_filename}  |  Analysed {when}  |  Report generated "
            f"{self.generated_on.strftime('%B %d, %Y')}",
            size=SMALL,
            color=MUTED,
        )

    def score_block(self) -> None:
        pdf, components = self.pdf, self.breakdown["components"]
        score = float(self.analysis.overall_score)
        skills, semantic = components["skill_coverage"], components["semantic_similarity"]

        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 34)
        pdf.set_text_color(*score_color(score))
        pdf.cell(38, 14, f"{score:.1f}")
        pdf.set_font("Helvetica", "", BODY)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 14, f"out of 100  -  {score_band(score)}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

        if self.breakdown.get("scoring"):
            self.scoring_table(self.breakdown["scoring"])
            for note in self.breakdown.get("notes", []):
                self.text(note, size=SMALL, color=MUTED)
            return

        skill_note = (
            f"{skills['matched_count']} of {skills['required_count']} skills from the job description "
            "appear in your resume."
            if skills["required_count"]
            else "No known skills were found in the job description."
        )
        self.bar(
            f"Skills (weight {round(skills['weight'] * 100)}%)",
            skills["value"], _percent(skills["value"]), skill_note,
        )
        self.bar(
            f"Meaning (weight {round(semantic['weight'] * 100)}%)",
            semantic["normalized"], _percent(semantic["normalized"]),
            f"Semantic similarity: raw cosine {semantic['raw_cosine']:.2f}, rescaled from "
            f"{semantic['floor']} to {semantic['ceiling']}.",
        )
        if self.insights:
            keywords, experience = self.insights["keywords"], self.insights["experience"]
            self.bar(
                "Keywords (context)", keywords["score"], _percent(keywords["score"]),
                f"{len(keywords['matched'])} of {keywords['total']} non-skill keywords found. "
                "Does not change the overall score.",
            )
            self.bar(
                "Experience (context)", experience["score"], _percent(experience["score"]),
                experience["note"] + " Does not change the overall score.",
            )
        for note in self.breakdown.get("notes", []):
            self.text(note, size=SMALL, color=MUTED)

    def scoring_table(self, scoring: dict) -> None:
        self.table(
            ["Component", "Weight", "Result", "Points"],
            [
                [
                    c["label"],
                    _weight_text(c),
                    _percent(c["value"]),
                    f"{c['points']:.1f}",
                ]
                for c in scoring["components"]
            ] + [["ATS-style match score", "100", "", f"{scoring['overall']:.1f}"]],
            (70, 50, 30, 30),
        )
        self.pdf.ln(2)
        for c in scoring["components"]:
            self.text(f"{c['label']}: {c['detail']}", size=SMALL, color=MUTED)

    def skills_block(self) -> None:
        matched, missing = self.breakdown["matched_skills"], self.breakdown["missing_skills"]
        self.heading("Skills")
        self.text(f"On your resume ({len(matched)})", style="B")
        self.text(", ".join(matched) if matched else "None of the skills in the job description were found.", gap=1.5)
        self.text(f"Missing from your resume ({len(missing)})", style="B")
        self.text(", ".join(missing) if missing else "Nothing missing.", gap=1.5)

        related = self.breakdown.get("related_skills", [])[:RELATED_SHOWN]
        if related:
            self.text("Related skills you already have", style="B")
            self.bullets([
                f"{item['missing_skill']} is close in meaning to {item['similar_resume_skill']} "
                f"(similarity {item['similarity']:.2f})"
                for item in related
            ])

    def insights_blocks(self) -> None:
        insights = self.insights
        if not insights:
            self.heading("Detailed insights")
            self.text(
                "This analysis was saved before the detailed insights existed. Re-run it in "
                "CareerLens to add skill categories, a comparison table, keywords and experience.",
                color=MUTED,
            )
            return

        categories = [c for c in insights["category_coverage"] if c["required"] > 0]
        if categories:
            self.heading("Coverage by skill category")
            self.table(
                ["Category", "Matched", "Required", "Coverage"],
                [[c["category"], str(c["matched"]), str(c["required"]), _percent(c["coverage"])]
                 for c in categories],
                (70, 30, 30, 50),
            )

        rows = insights["skill_table"][:SKILL_TABLE_LIMIT]
        if rows:
            self.heading("Skill comparison")
            labels = {"matched": "Matched", "missing": "Missing", "unrequired": "Not required"}
            self.table(
                ["Skill", "Category", "In resume", "In job", "Status"],
                [[r["skill"], r["category"], str(r["resume_count"]), str(r["job_count"]),
                  labels[r["status"]]] for r in rows],
                (40, 45, 25, 22, 38),
            )
            hidden = len(insights["skill_table"]) - len(rows)
            if hidden > 0:
                self.text(f"{hidden} more skill(s) not shown.", size=SMALL, color=MUTED)

        experience, signals, keywords = insights["experience"], insights["job_signals"], insights["keywords"]
        self.heading("Experience, work policy and keywords")
        asked = (f"{experience['required_years']}+ years" if experience["required_years"] is not None
                 else "no stated minimum")
        have = (f"{experience['resume_years']} years ({experience['basis']})"
                if experience["resume_years"] is not None else "no readable duration")
        self.text(f"The job asks for {asked}. Your resume shows {have}.")
        self.text(experience["note"] + " Year-only dates count as whole calendar years, so this is an estimate.",
                  size=SMALL, color=MUTED, gap=1.5)
        if signals["work_policy"]:
            self.text("Work policy mentioned: " + ", ".join(signals["work_policy"]), gap=1.5)
        if keywords["matched"]:
            self.text("Keywords found in your resume: " + ", ".join(keywords["matched"]))
        if keywords["missing"]:
            self.text("Keywords not found: " + ", ".join(keywords["missing"]))
        self.text("Keywords compare words, not meaning.", size=SMALL, color=MUTED)

    def passages_block(self) -> None:
        passages = self.breakdown.get("top_matching_passages", [])[:PASSAGES_SHOWN]
        if not passages:
            return
        self.heading("Best-matching passages")
        for passage in passages:
            self.text(f"Similarity {passage['similarity']:.2f}", size=SMALL, color=MUTED)
            self.text("Job: " + passage["job_passage"][:PASSAGE_CHARS].replace("\n", " "), size=9)
            self.text("Closest resume text: " + passage["resume_passage"][:PASSAGE_CHARS].replace("\n", " "),
                      size=9, gap=2)

    def ai_block(self) -> None:
        self.heading("AI feedback")
        recs = self.recommendations
        if not recs:
            self.text("AI feedback has not been generated for this analysis.", color=MUTED)
            return

        content = recs["content"]
        if content.get("overall_assessment"):
            self.text("Overall assessment", style="B")
            self.text(content["overall_assessment"], gap=1.5)
        if content.get("summary"):
            self.text(content["summary"], gap=1.5)

        if content.get("strengths"):
            self.text("Strengths, with evidence from your resume", style="B")
            for strength in content["strengths"]:
                self.text(strength["title"], style="B", size=9.5)
                self.text(f"\"{strength['evidence_quote']}\"", style="I", size=9, color=MUTED)
                self.text(strength["why_it_matters"], size=9, gap=1.5)
        if content.get("skill_gap_explanations"):
            self.text("Skill gaps", style="B")
            for gap in content["skill_gap_explanations"]:
                self.text(gap["skill"], style="B", size=9.5)
                self.text(gap["why_it_matters"], size=9)
                self.text("How to close it: " + gap["how_to_close_gap"], size=9, gap=1.5)
        if content.get("resume_improvements"):
            self.text("Resume improvements", style="B")
            self.bullets([
                f"[{item['priority']}] {item['section']}: {item['suggestion']}"
                for item in content["resume_improvements"]
            ])

        dropped = (recs.get("meta") or {}).get("strengths_dropped", 0)
        footnote = f"Generated by {recs.get('model', 'an AI model')}. AI suggestions can be wrong; review them before using."
        if dropped:
            footnote += f" {dropped} suggested strength(s) were removed because their quote was not found in the resume."
        self.pdf.ln(1)
        self.text(footnote, size=SMALL, color=MUTED)

    def method_block(self) -> None:
        components = self.breakdown["components"]
        skill_w = round(components["skill_coverage"]["weight"] * 100)
        sem_w = round(components["semantic_similarity"]["weight"] * 100)
        self.heading("How to read this report")
        if self.breakdown.get("scoring"):
            self.bullets([
                "Score = keywords 30 + skills 25 + experience 20 + education 10 + structure 10 + "
                "semantic 5 points, each multiplied by that component's result (0-100%).",
                "A component that cannot be measured for a posting is left out; its weight is shared "
                "among the other job-fit components so they still total 90 points. Resume structure "
                "always keeps its own 10 points.",
                "The weights are fixed heuristics, not values trained on hiring outcomes.",
                "Skills are detected from a curated list, so a skill outside that list is not seen.",
                "This is an ATS-style estimate, not the score of any real applicant tracking system: "
                "those parse differently and do not publish their rules.",
                "A high score does not guarantee an interview, and a low score does not rule you out.",
            ])
            return
        self.bullets([
            f"Overall score = {skill_w}% skill coverage + {sem_w}% semantic similarity. The weights "
            "and the rescaling bounds are fixed heuristics, not values trained on hiring outcomes.",
            "Skills are detected from a curated list, so a skill outside that list is not seen.",
            "This is not an ATS score: applicant tracking systems parse differently and do not "
            "publish their rules.",
            "A high score does not guarantee an interview, and a low score does not rule you out.",
        ])

    def build(self) -> bytes:
        self.title_block()
        self.score_block()
        self.skills_block()
        self.insights_blocks()
        self.passages_block()
        self.ai_block()
        self.method_block()
        return bytes(self.pdf.output())


def build_report_pdf(analysis, resume_filename: str, generated_on: date | None = None) -> bytes:
    return _Builder(analysis, clean(resume_filename) or "resume.pdf", generated_on or date.today()).build()
