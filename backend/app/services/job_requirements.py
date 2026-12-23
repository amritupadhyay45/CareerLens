"""What a job posting asks for, split into must-haves and nice-to-haves.

Rule-based and deliberately conservative: a line counts as "nice to have" only
when it says so ("is a plus", "preferred", a "Nice to have" heading above it...).
Anything unmarked is treated as required.
"""

import bisect
import re
from dataclasses import dataclass
from datetime import date

from app.services.resume_structure import parse_date_ranges
from app.services.skill_extractor import extract_skills, find_skill_mentions

OPTIONAL_MARKER = re.compile(
    r"\ba\s+plus\b|\bnice[- ]to[- ]have\b|\bgood[- ]to[- ]have\b|\bbonus\b|\bpreferred\b"
    r"|\bdesirable\b|\badvantag(?:e|eous)\b|\boptional\b|\bideally\b",
    re.IGNORECASE,
)
BULLET_PREFIXES = ("•", "-", "*", "·", "–", "—", "▪", "●")
MAX_HEADING_WORDS = 6


@dataclass(frozen=True)
class JobLine:
    start: int
    end: int
    optional: bool


HEADING_CONNECTORS = frozenset("to and of for the or in a have with on".split())


def _is_heading(line: str) -> bool:
    """A short title-like line or one ending in a colon ("Requirements", "Nice to have:").

    Short sentences such as "AWS knowledge preferred" are not headings, so their own
    optional marker is kept and they cannot switch a whole section to optional.
    """
    words = line.split()
    if not 0 < len(words) <= MAX_HEADING_WORDS:
        return False
    if line.startswith(BULLET_PREFIXES) or line.rstrip().endswith((".", ";")):
        return False
    if line.rstrip().endswith(":"):
        return True
    return all(
        word[0].isupper() or word.lower().strip(":") in HEADING_CONNECTORS
        for word in words
        if word[0].isalpha()
    )


def classify_lines(job_text: str) -> list[JobLine]:
    """Every non-blank line with an `optional` flag.

    A heading such as "Nice to have" or "Preferred qualifications" makes the lines
    below it optional until the next heading. A line with text after a colon
    ("Nice to have: Kubernetes") is an inline label: it is optional itself but does
    not switch the section.
    """
    lines: list[JobLine] = []
    in_optional_section = False
    offset = 0
    for raw in job_text.splitlines(keepends=True):
        stripped = raw.strip()
        start, end = offset, offset + len(raw)
        offset = end
        if not stripped:
            continue
        inline_label = ":" in stripped and stripped.split(":", 1)[1].strip() != ""
        if _is_heading(stripped) and not inline_label:
            in_optional_section = bool(OPTIONAL_MARKER.search(stripped))
            lines.append(JobLine(start, end, optional=in_optional_section))
        else:
            lines.append(
                JobLine(start, end, in_optional_section or bool(OPTIONAL_MARKER.search(stripped)))
            )
    return lines


def is_optional_at(lines: list[JobLine], offset: int, _starts: list[int] | None = None) -> bool:
    starts = _starts if _starts is not None else [line.start for line in lines]
    index = bisect.bisect_right(starts, offset) - 1
    return index >= 0 and lines[index].optional and offset < lines[index].end


def split_skills(job_text: str) -> tuple[list[str], list[str]]:
    """(required, nice_to_have) taxonomy skills, each in taxonomy order.

    A skill mentioned in both a required and an optional line counts as required.
    """
    lines = classify_lines(job_text)
    starts = [line.start for line in lines]
    required: set[str] = set()
    optional: set[str] = set()
    for mention in find_skill_mentions(job_text):
        (optional if is_optional_at(lines, mention.start, starts) else required).add(mention.skill)

    ordered = extract_skills(job_text)
    return (
        [skill for skill in ordered if skill in required],
        [skill for skill in ordered if skill in optional and skill not in required],
    )


# ---- education -----------------------------------------------------------------------

LEVEL_LABELS = {1: "diploma", 2: "bachelor's", 3: "master's", 4: "doctorate"}
LEVEL_PATTERNS: list[tuple[int, re.Pattern[str]]] = [
    (4, re.compile(r"\bph\.?\s?d\b|\bdoctorate\b|\bdoctoral\b", re.IGNORECASE)),
    (3, re.compile(
        r"\bmaster(?:'?s)?\b|\bm\.?\s?tech\b|\bm\.?\s?sc\b|\bmba\b|\bm\.s\.|\bpost[- ]?graduate\b",
        re.IGNORECASE,
    )),
    (2, re.compile(
        r"\bbachelor(?:'?s)?\b|\bb\.?\s?tech\b|\bb\.e\b\.?|\bb\.?\s?sc\b|\bb\.s\.|\bundergraduate\b"
        r"|\bbca\b|\bbba\b",
        re.IGNORECASE,
    )),
    (1, re.compile(r"\bdiploma\b", re.IGNORECASE)),
]

FIELD_GROUPS: dict[str, tuple[str, ...]] = {
    "computer science": (
        "computer science", "computer engineering", "software engineering", "information technology",
        "information systems", "computer applications", "computing", "cse",
    ),
    "engineering": ("engineering",),
    "data and mathematics": (
        "data science", "statistics", "mathematics", "applied mathematics", "analytics",
    ),
    "electronics": ("electronics", "electrical", "telecommunication"),
    "business": ("business", "management", "commerce", "economics", "finance", "marketing"),
    "design": ("design", "fine arts", "architecture"),
}
RELATED_FIELD = re.compile(r"\b(?:or|and/or)\s+(?:a\s+)?(?:related|relevant|similar|equivalent)\b|\bequivalent\b", re.IGNORECASE)
IN_PROGRESS_WORDS = re.compile(r"\bpursuing\b|\bexpected\b|\bfinal[- ]year\b|\bcurrently\b|\bongoing\b|\bpresent\b", re.IGNORECASE)


def _levels_in(text: str) -> list[int]:
    return [level for level, pattern in LEVEL_PATTERNS if pattern.search(text)]


def _fields_in(text: str) -> list[str]:
    lowered = text.lower()
    return [
        group for group, aliases in FIELD_GROUPS.items()
        if any(re.search(rf"\b{re.escape(alias)}\b", lowered) for alias in aliases)
    ]


def education_requirement(job_text: str) -> dict:
    """The degree level and field the posting asks for (optional lines are ignored)."""
    lines = classify_lines(job_text)
    required_text = " ".join(job_text[line.start : line.end] for line in lines if not line.optional)
    levels = _levels_in(required_text)
    return {
        "level": min(levels) if levels else None,
        "fields": _fields_in(required_text) if levels or re.search(r"\bdegree\b", required_text, re.I) else [],
        "or_related": bool(RELATED_FIELD.search(required_text)),
    }


def resume_education(section_text: str, today: date | None = None) -> dict:
    """Highest degree level, fields of study and whether a degree is still in progress."""
    today = today or date.today()
    levels = _levels_in(section_text)
    today_index = today.year * 12 + today.month - 1
    future_end = any(
        item.end > today_index for item in parse_date_ranges(section_text, today, clamp=False)
    )
    return {
        "level": max(levels) if levels else None,
        "fields": _fields_in(section_text),
        "in_progress": future_end or bool(IN_PROGRESS_WORDS.search(section_text)),
    }


def education_score(requirement: dict, resume: dict) -> tuple[float | None, str]:
    """(value 0..1 or None when the posting states no requirement, explanation)."""
    parts: list[float] = []
    notes: list[str] = []
    ask = requirement["level"]

    if ask is not None:
        have = resume["level"]
        if have is None:
            parts.append(0.0)
            notes.append(f"the job asks for a {LEVEL_LABELS[ask]} degree; none was found in your resume")
        elif have >= ask:
            parts.append(0.75 if resume["in_progress"] else 1.0)
            state = "in progress" if resume["in_progress"] else "completed"
            notes.append(f"the job asks for a {LEVEL_LABELS[ask]} degree; your {LEVEL_LABELS[have]} degree is {state}")
        elif have == ask - 1:
            parts.append(0.5)
            notes.append(f"the job asks for a {LEVEL_LABELS[ask]} degree; your resume shows a {LEVEL_LABELS[have]} degree")
        else:
            parts.append(0.0)
            notes.append(f"the job asks for a {LEVEL_LABELS[ask]} degree; your highest is {LEVEL_LABELS[have]}")

    if requirement["fields"]:
        wanted = ", ".join(requirement["fields"])
        if set(requirement["fields"]) & set(resume["fields"]):
            parts.append(1.0)
            notes.append(f"your field of study matches ({wanted})")
        else:
            found = ", ".join(resume["fields"]) or "no field of study"
            if requirement["or_related"]:
                parts.append(0.5)
                notes.append(
                    f"the job asks for {wanted} \"or related\"; your resume shows {found}, so half credit"
                )
            else:
                parts.append(0.0)
                notes.append(f"the job asks for {wanted}; your resume shows {found}")

    if not parts:
        return None, "The job description does not state a degree or field of study."
    return sum(parts) / len(parts), "; ".join(notes).capitalize() + "."
