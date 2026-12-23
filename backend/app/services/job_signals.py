"""Facts stated in a job description: required years and work policy."""

import re

MAX_REASONABLE_YEARS = 30
CONTEXT_CHARS = 60

_RANGE_YEARS = re.compile(r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*years?", re.IGNORECASE)
_SINGLE_YEARS = re.compile(r"(\d{1,2})\s*\+?\s*years?", re.IGNORECASE)

_WORK_POLICY = {
    "remote": re.compile(r"\bremote\b", re.IGNORECASE),
    "hybrid": re.compile(r"\bhybrid\b", re.IGNORECASE),
    "on-site": re.compile(r"\bon-?\s?site\b|\bin[- ]office\b", re.IGNORECASE),
}


def _mentions_experience(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - CONTEXT_CHARS) : end + CONTEXT_CHARS].lower()
    return "experience" in window or "exp." in window


def required_years(text: str) -> int | None:
    """Largest minimum number of years of experience the posting asks for.

    Only numbers that sit near the word "experience" count, so "founded 10
    years ago" is ignored. A range such as "2-4 years" contributes its minimum.
    """
    found: list[int] = []
    for match in _RANGE_YEARS.finditer(text):
        if _mentions_experience(text, match.start(), match.end()):
            found.append(int(match.group(1)))
    for match in _SINGLE_YEARS.finditer(text):
        if _RANGE_YEARS.search(text, max(0, match.start() - 4), match.end()):
            continue
        if _mentions_experience(text, match.start(), match.end()):
            found.append(int(match.group(1)))

    valid = [years for years in found if 0 < years <= MAX_REASONABLE_YEARS]
    return max(valid) if valid else None


def work_policy(text: str) -> list[str]:
    return [label for label, pattern in _WORK_POLICY.items() if pattern.search(text)]
