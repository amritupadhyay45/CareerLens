"""Section and date parsing for plain resume text.

Heuristics only: headings are recognised from a fixed alias list, and dates
from "Mon YYYY - Mon YYYY / Present" style ranges. Anything it cannot read it
reports as unknown instead of guessing.
"""

import re
from dataclasses import dataclass, field
from datetime import date

SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary", "professional summary", "career summary", "objective", "career objective",
        "profile", "professional profile", "about me",
    ),
    "experience": (
        "experience", "work experience", "professional experience", "internship experience",
        "internships", "internship", "employment", "employment history", "work history",
        "career history",
    ),
    "education": (
        "education", "academic background", "academics", "qualifications",
        "educational qualifications",
    ),
    "skills": (
        "skills", "technical skills", "core skills", "key skills", "skills and tools",
        "tools and technologies", "technologies",
    ),
    "projects": (
        "projects", "personal projects", "academic projects", "key projects",
        "selected projects",
    ),
    "certifications": ("certifications", "certificates", "licenses", "courses", "training"),
    "activities": (
        "activities", "extracurricular", "extracurricular activities", "volunteering",
        "leadership", "achievements", "awards", "honors",
    ),
    "languages": ("languages",),
    "other": ("references", "publications", "interests", "hobbies"),
}

_BULLETS = ("•", "-", "*", "·", "–", "—", "▪", "●")
_SMALL_WORDS = {"and", "of", "&", "the", "in"}
MAX_HEADING_WORDS = 5

MONTH_NUMBERS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
DATE_RANGE = re.compile(
    rf"(?:\b(?P<m1>{_MONTH})\.?,?\s+)?(?P<y1>(?:19|20)\d{{2}})\s*(?:-|–|—|to)\s*"
    rf"(?:(?:\b(?P<m2>{_MONTH})\.?,?\s+)?(?P<y2>(?:19|20)\d{{2}})"
    rf"|(?P<present>present|current|now|ongoing|till\s+date))",
    re.IGNORECASE,
)


@dataclass
class ParsedStructure:
    sections: dict[str, str] = field(default_factory=dict)
    headings: list[tuple[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class DateRange:
    start: int
    end: int
    label: str


def _normalise(line: str) -> str:
    cleaned = re.sub(r"[^a-z& ]", " ", line.lower()).replace("&", " and ")
    return re.sub(r"\s+", " ", cleaned).strip()


def _looks_like_heading(line: str) -> bool:
    words = line.split()
    if not 1 <= len(words) <= MAX_HEADING_WORDS:
        return False
    if line.startswith(_BULLETS) or any(ch.isdigit() for ch in line):
        return False
    if any(mark in line for mark in ("|", ",", "@")) or line.endswith("."):
        return False
    if ":" in line and not line.endswith(":"):
        return False
    if line.isupper():
        return True
    return all(w[0].isupper() or w.lower() in _SMALL_WORDS for w in words if w[0].isalpha())


def _match_section(line: str) -> str | None:
    if not _looks_like_heading(line):
        return None
    normalised = _normalise(line)
    for section, aliases in SECTION_ALIASES.items():
        if normalised in aliases:
            return section

    padded = f" {normalised} "
    best: tuple[int, str] | None = None
    for section, aliases in SECTION_ALIASES.items():
        for alias in aliases:
            position = padded.find(f" {alias} ")
            if position != -1 and (best is None or position < best[0]):
                best = (position, section)
    return best[1] if best else None


def parse_structure(text: str) -> ParsedStructure:
    buckets: dict[str, list[str]] = {"header": []}
    headings: list[tuple[str, str]] = []
    current = "header"

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        section = _match_section(line)
        if section is not None:
            current = section
            headings.append((section, line))
            buckets.setdefault(section, [])
            continue
        buckets[current].append(line)

    return ParsedStructure(
        sections={name: "\n".join(lines) for name, lines in buckets.items() if lines},
        headings=headings,
    )


def _month_index(year: int, month: int | None, default_month: int) -> int:
    return year * 12 + ((month or default_month) - 1)


def parse_date_ranges(text: str, today: date, *, clamp: bool = True) -> list[DateRange]:
    """Month-indexed ranges.

    With `clamp` (the default, used for experience totals) ranges are cut off at
    today and ranges that start in the future are dropped. Without it, future
    end dates are kept, which suits a timeline of an ongoing degree.

    A year with no month counts as January when starting and December when
    ending, so "2021 - 2023" is treated as three calendar years.
    """
    today_index = today.year * 12 + today.month - 1
    ranges: list[DateRange] = []

    for match in DATE_RANGE.finditer(text):
        start_month = MONTH_NUMBERS[match["m1"][:3].lower()] if match["m1"] else None
        start = _month_index(int(match["y1"]), start_month, 1)

        if match["present"]:
            end = today_index
        else:
            end_month = MONTH_NUMBERS[match["m2"][:3].lower()] if match["m2"] else None
            end = _month_index(int(match["y2"]), end_month, 12)

        if clamp:
            end = min(end, today_index)
            if start > today_index:
                continue
        if end < start:
            continue
        ranges.append(DateRange(start=start, end=end, label=match.group(0).strip()))

    return ranges


def merge_ranges(ranges: list[DateRange]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for item in sorted(ranges, key=lambda r: r.start):
        if merged and item.start <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], item.end))
        else:
            merged.append((item.start, item.end))
    return merged


def experience_months(structure: ParsedStructure, today: date) -> int | None:
    """Total months of dated work experience, or None if it cannot be read."""
    experience_text = structure.sections.get("experience")
    if not experience_text:
        return None
    ranges = parse_date_ranges(experience_text, today)
    if not ranges:
        return None
    return sum(end - start + 1 for start, end in merge_ranges(ranges))
