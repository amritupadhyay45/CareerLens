"""Resume quality checklist.

A rule-based checklist of widely repeated resume best practices, scored out of
100. It is NOT an ATS score: every applicant tracking system parses
differently and none publish their rules. The point values below are
hand-chosen weights, not values fitted to hiring outcomes.

Rubric (maximum points):
  Contact information      15  email 5, phone 5, profile link (LinkedIn/GitHub/site) 5
  Section structure        20  experience or projects 8, education 6, skills 6
  Summary                  10  a 20-90 word summary
  Bullet points            20  bullets used 8, sensible length 6, action verbs 6
  Quantified impact        10  share of bullets containing a number
  Dates                    10  dated experience 5, one date style 5
  Employment gaps           5  no gap over 6 months between dated roles
  Length                    5  250-900 words
  Parser-friendly text      5  few unreadable characters 2, 3+ standard headings 3

A category that cannot be judged (for example, gaps with fewer than two dated
roles) is excluded from the total instead of counting as zero.
"""

import re
import unicodedata
from datetime import date

from app.services.resume_structure import (
    DATE_RANGE,
    ParsedStructure,
    merge_ranges,
    parse_date_ranges,
    parse_structure,
)

GAP_MONTHS_THRESHOLD = 6
SUMMARY_WORDS = (20, 90)
LENGTH_IDEAL = (250, 900)
LENGTH_ACCEPTABLE = (150, 1200)
BULLET_WORDS_IDEAL = (8, 28)
BULLET_WORDS_ACCEPTABLE = (5, 40)
QUANTIFIED_TARGET = 0.3
ACTION_VERB_TARGET = 0.5
ODD_CHARACTER_LIMIT = 0.005
MIN_SECTIONS = 3
GOOD_RATIO, WARN_RATIO = 0.8, 0.5
EXAMPLE_LIMIT = 2

BULLET_MARKERS = ("•", "-", "*", "·", "▪", "●", "–", "—")
PROFILE_LINK = re.compile(r"linkedin\.com|github\.com|gitlab\.com|https?://|www\.", re.IGNORECASE)

ACTION_VERBS = frozenset(
    """
    achieved analyzed analysed architected automated built collaborated configured
    conducted connected coordinated created debugged delivered deployed designed developed
    directed documented drove enabled engineered enhanced established evaluated executed
    expanded fixed generated handled implemented improved increased initiated integrated
    introduced launched led maintained managed mentored migrated modeled monitored
    optimized organized organised owned partnered performed planned presented processed
    produced programmed reduced refactored released researched resolved reviewed scaled
    secured shipped simplified solved spearheaded streamlined supported tested trained
    tuned upgraded validated volunteered wrote contributed participated assisted
    prepared compiled facilitated administered executed demonstrated
    """.split()
)


def _words(text: str) -> int:
    return len(text.split())


def _status(score: int, maximum: int, applicable: bool) -> str:
    if not applicable:
        return "not_applicable"
    ratio = score / maximum
    if ratio >= GOOD_RATIO:
        return "good"
    return "warn" if ratio >= WARN_RATIO else "bad"


def _category(key: str, title: str, maximum: int, checks: list[tuple[int, bool, str]],
              applicable: bool = True) -> dict:
    """checks: (points awarded, passed, message)."""
    score = sum(points for points, _passed, _text in checks) if applicable else 0
    return {
        "key": key,
        "title": title,
        "score": score,
        "max": maximum,
        "applicable": applicable,
        "status": _status(score, maximum, applicable),
        "findings": [{"ok": passed, "text": text} for _points, passed, text in checks],
    }


def extract_bullets(text: str) -> list[str]:
    """Bullet texts; wrapped continuation lines (starting lowercase) are joined."""
    bullets: list[list[str]] = []
    current: list[str] | None = None
    marker_chars = "".join(BULLET_MARKERS) + " "
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(BULLET_MARKERS):
            current = [line.lstrip(marker_chars)]
            bullets.append(current)
        elif current is not None and line[0].islower():
            current.append(line)
        else:
            current = None
    return [" ".join(parts) for parts in bullets if parts and parts[0]]


def _contact(parsed: dict, text: str) -> dict:
    has_email = bool(parsed.get("emails"))
    has_phone = bool(parsed.get("phones"))
    has_link = bool(PROFILE_LINK.search(text))
    return _category("contact", "Contact information", 15, [
        (5 if has_email else 0, has_email,
         "Email address found." if has_email else "No email address found."),
        (5 if has_phone else 0, has_phone,
         "Phone number found." if has_phone else "No phone number found."),
        (5 if has_link else 0, has_link,
         "Profile link found (LinkedIn, GitHub or website)." if has_link
         else "No LinkedIn, GitHub or portfolio URL found. Recruiters often look for one."),
    ])


def _sections(structure: ParsedStructure) -> dict:
    found = structure.sections
    has_work = "experience" in found or "projects" in found
    has_edu = "education" in found
    has_skills = "skills" in found
    return _category("sections", "Section structure", 20, [
        (8 if has_work else 0, has_work,
         "Experience or Projects section found." if has_work
         else "No Experience or Projects section recognised."),
        (6 if has_edu else 0, has_edu,
         "Education section found." if has_edu else "No Education section recognised."),
        (6 if has_skills else 0, has_skills,
         "Skills section found." if has_skills else "No Skills section recognised."),
    ])


def _summary(structure: ParsedStructure) -> dict:
    text = structure.sections.get("summary", "")
    count = _words(text)
    low, high = SUMMARY_WORDS
    if count == 0:
        return _category("summary", "Summary", 10, [
            (0, False, "No summary section found. A 2-4 line summary helps a skim read."),
        ])
    if low <= count <= high:
        return _category("summary", "Summary", 10, [
            (10, True, f"Summary length is good ({count} words)."),
        ])
    problem = "short" if count < low else "long"
    return _category("summary", "Summary", 10, [
        (5, False, f"Summary is {problem} ({count} words); aim for {low}-{high}."),
    ])


def _bullets(structure: ParsedStructure) -> tuple[dict, list[str]]:
    body = "\n".join(
        structure.sections[name] for name in ("experience", "projects") if name in structure.sections
    )
    bullets = extract_bullets(body)
    if not body:
        return _category("bullets", "Bullet points", 20, [], applicable=False), bullets
    if not bullets:
        return _category("bullets", "Bullet points", 20, [
            (0, False, "No bullet points found in Experience or Projects. Bullets scan faster than paragraphs."),
        ]), bullets

    lengths = [_words(b) for b in bullets]
    average = sum(lengths) / len(lengths)
    ideal_low, ideal_high = BULLET_WORDS_IDEAL
    ok_low, ok_high = BULLET_WORDS_ACCEPTABLE
    if ideal_low <= average <= ideal_high:
        length_points, length_ok = 6, True
        length_text = f"Bullets are a good length (average {average:.0f} words)."
    elif ok_low <= average <= ok_high:
        length_points, length_ok = 3, False
        length_text = f"Bullets average {average:.0f} words; {ideal_low}-{ideal_high} reads best."
    else:
        length_points, length_ok = 0, False
        length_text = f"Bullets average {average:.0f} words; {ideal_low}-{ideal_high} reads best."

    starts = [re.sub(r"[^a-z]", "", b.split()[0].lower()) for b in bullets]
    verb_ratio = sum(1 for word in starts if word in ACTION_VERBS) / len(bullets)
    weak = [b for b, word in zip(bullets, starts, strict=True) if word not in ACTION_VERBS]
    verb_points = round(6 * min(1.0, verb_ratio / ACTION_VERB_TARGET))
    verb_ok = verb_ratio >= ACTION_VERB_TARGET
    verb_text = f"{verb_ratio:.0%} of bullets start with an action verb."
    if not verb_ok and weak:
        examples = "; ".join(f'"{b[:50]}"' for b in weak[:EXAMPLE_LIMIT])
        verb_text += f" Not starting with one: {examples}."

    return _category("bullets", "Bullet points", 20, [
        (8, True, f"{len(bullets)} bullet points found."),
        (length_points, length_ok, length_text),
        (verb_points, verb_ok, verb_text),
    ]), bullets


def _impact(bullets: list[str]) -> dict:
    if not bullets:
        return _category("impact", "Quantified impact", 10, [], applicable=False)
    ratio = sum(1 for b in bullets if re.search(r"\d", b)) / len(bullets)
    points = round(10 * min(1.0, ratio / QUANTIFIED_TARGET))
    ok = ratio >= QUANTIFIED_TARGET
    text = f"{ratio:.0%} of bullets contain a number."
    if not ok:
        text += " Add counts, sizes or results where you honestly can."
    return _category("impact", "Quantified impact", 10, [(points, ok, text)])


def _date_style(label: str) -> str:
    return "month-year" if re.search(r"[A-Za-z]{3}", label) else "year-only"


def _dates(structure: ParsedStructure, today: date) -> dict:
    experience = structure.sections.get("experience")
    if not experience:
        return _category("dates", "Dates", 10, [], applicable=False)
    labels = [m.group(0) for m in DATE_RANGE.finditer(experience)]
    if not labels:
        return _category("dates", "Dates", 10, [
            (0, False, "No readable dates in Experience. Use 'Mon YYYY - Mon YYYY'."),
        ])
    styles = {_date_style(label) for label in labels}
    consistent = len(styles) == 1
    return _category("dates", "Dates", 10, [
        (5, True, f"{len(labels)} dated role(s) found in Experience."),
        (5 if consistent else 0, consistent,
         "Dates use one consistent style." if consistent
         else "Dates mix 'Mon YYYY' and year-only styles. Pick one."),
    ])


def _month_label(index: int) -> str:
    return f"{index // 12}-{index % 12 + 1:02d}"


def _gaps(structure: ParsedStructure, today: date) -> tuple[dict, list[dict]]:
    experience = structure.sections.get("experience", "")
    ranges = parse_date_ranges(experience, today) if experience else []
    if len(ranges) < 2:
        return _category("gaps", "Employment gaps", 5, [], applicable=False), []
    merged = merge_ranges(ranges)

    gaps = []
    for (_s1, e1), (s2, _e2) in zip(merged, merged[1:], strict=False):
        months = s2 - e1 - 1
        if months > GAP_MONTHS_THRESHOLD:
            gaps.append({"start": _month_label(e1 + 1), "end": _month_label(s2 - 1), "months": months})

    if not gaps:
        return _category("gaps", "Employment gaps", 5, [
            (5, True, f"No gap longer than {GAP_MONTHS_THRESHOLD} months between dated roles."),
        ]), gaps
    longest = max(gaps, key=lambda g: g["months"])
    return _category("gaps", "Employment gaps", 5, [
        (0, False, f"{len(gaps)} gap(s) over {GAP_MONTHS_THRESHOLD} months; longest is "
                   f"{longest['months']} months ({longest['start']} to {longest['end']}). "
                   "A one-line note can help."),
    ]), gaps


def _length(text: str) -> dict:
    count = _words(text)
    low, high = LENGTH_IDEAL
    soft_low, soft_high = LENGTH_ACCEPTABLE
    if low <= count <= high:
        return _category("length", "Length", 5, [(5, True, f"{count} words: a good length.")])
    if soft_low <= count <= soft_high:
        return _category("length", "Length", 5, [
            (3, False, f"{count} words; {low}-{high} is the usual sweet spot."),
        ])
    return _category("length", "Length", 5, [
        (0, False, f"{count} words; {low}-{high} is the usual sweet spot."),
    ])


def _parser_friendly(text: str, structure: ParsedStructure) -> dict:
    odd = sum(
        1 for ch in text
        if ch == "\ufffd" or unicodedata.category(ch) in {"Co", "Cn", "Cs"}
    )
    ratio = odd / max(len(text), 1)
    clean = ratio <= ODD_CHARACTER_LIMIT
    headings = len({name for name, _ in structure.headings})
    enough = headings >= MIN_SECTIONS
    return _category("parser", "Parser-friendly text", 5, [
        (2 if clean else 0, clean,
         "Text extracts cleanly." if clean
         else "Some characters did not extract (icons or custom fonts). Parsers may drop them."),
        (3 if enough else 0, enough,
         f"{headings} standard section headings recognised." if enough
         else f"Only {headings} standard section heading(s) recognised; use plain names like "
              "Experience, Education, Skills."),
    ])


def _clean_label(line: str, date_text: str) -> str:
    pieces = [part.strip(" ,()•–—-") for part in line.replace(date_text, "").split("|")]
    return " · ".join(piece for piece in pieces if piece)


def _timeline(structure: ParsedStructure, today: date) -> dict:
    items: list[dict] = []
    today_index = today.year * 12 + today.month - 1
    for kind in ("experience", "education"):
        previous_line = ""
        for raw in structure.sections.get(kind, "").splitlines():
            line = raw.strip()
            ranges = parse_date_ranges(line, today, clamp=(kind == "experience"))
            if ranges:
                span = ranges[0]
                label = _clean_label(line, span.label)
                # A degree is usually named on the line above its date line.
                if kind == "education" and previous_line and not DATE_RANGE.search(previous_line):
                    label = previous_line
                items.append({
                    "kind": kind,
                    "label": (label or previous_line or kind.title())[:120],
                    "start": _month_label(span.start),
                    "end": _month_label(span.end),
                    "months": span.end - span.start + 1,
                    "ongoing": span.end >= today_index,
                })
            previous_line = line
    return {"items": items}


def build_quality_report(text: str, parsed_data: dict, today: date | None = None) -> dict:
    today = today or date.today()
    structure = parse_structure(text)

    bullets_category, bullets = _bullets(structure)
    gaps_category, gaps = _gaps(structure, today)
    categories = [
        _contact(parsed_data, text),
        _sections(structure),
        _summary(structure),
        bullets_category,
        _impact(bullets),
        _dates(structure, today),
        gaps_category,
        _length(text),
        _parser_friendly(text, structure),
    ]

    scored = [c for c in categories if c["applicable"]]
    earned = sum(c["score"] for c in scored)
    possible = sum(c["max"] for c in scored)
    timeline = _timeline(structure, today)
    timeline["gaps"] = gaps

    return {
        "score": round(100 * earned / possible, 1) if possible else 0.0,
        "points": {"earned": earned, "possible": possible},
        "categories": categories,
        "strengths": [
            {"category": c["title"], "text": f"{c['score']}/{c['max']} points"}
            for c in categories if c["status"] == "good"
        ],
        "improvements": [
            {"category": c["title"], "text": finding["text"]}
            for c in categories for finding in c["findings"] if not finding["ok"]
        ],
        "stats": {
            "words": _words(text),
            "bullets": len(bullets),
            "sections": sorted({name for name, _ in structure.headings}),
        },
        "timeline": timeline,
    }
