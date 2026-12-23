"""Rule-based resume parsing service.

Uses a spaCy pipeline with a PhraseMatcher against a curated skill
taxonomy, plus regex heuristics for contact details and years of
experience. This is our Phase 3 baseline; Phase 4 adds semantic
matching with Sentence Transformers on top of this.
"""

import re
from dataclasses import dataclass
from functools import lru_cache

import spacy
from spacy.language import Language
from spacy.matcher import PhraseMatcher

from app.services.skills_taxonomy import CASE_SENSITIVE_SKILLS, SKILLS

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
# Broad candidate pattern; validated by digit count afterwards so formats
# like "+91 98765 43210" (5+5 split) and "+1 415 555 0132" both work.
PHONE_PATTERN = re.compile(r"\+?\d[\d\s().-]{8,}\d")
YEARS_PATTERN = re.compile(r"(\d{1,2})\s*\+?\s*years?\b", re.IGNORECASE)

MAX_REASONABLE_EXPERIENCE_YEARS = 40


@lru_cache(maxsize=1)
def _get_skill_matcher() -> tuple[Language, PhraseMatcher, PhraseMatcher]:
    nlp = spacy.load("en_core_web_sm")

    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    for canonical_name, surface_forms in SKILLS.items():
        matcher.add(canonical_name, [nlp.make_doc(form) for form in surface_forms])

    case_sensitive_matcher = PhraseMatcher(nlp.vocab, attr="ORTH")
    for canonical_name, surface_forms in CASE_SENSITIVE_SKILLS.items():
        case_sensitive_matcher.add(
            canonical_name, [nlp.make_doc(form) for form in surface_forms]
        )

    return nlp, matcher, case_sensitive_matcher


def _extract_emails(text: str) -> list[str]:
    return sorted({match.lower() for match in EMAIL_PATTERN.findall(text)})


def _extract_phones(text: str) -> list[str]:
    candidates = PHONE_PATTERN.findall(text)
    return [
        c.strip()
        for c in candidates
        if 10 <= sum(ch.isdigit() for ch in c) <= 15
    ]


def _extract_years_of_experience(text: str) -> int | None:
    years = [
        int(value)
        for value in YEARS_PATTERN.findall(text)
        if int(value) <= MAX_REASONABLE_EXPERIENCE_YEARS
    ]
    return max(years) if years else None


def _extract_candidate_name(text: str, nlp: Language) -> str | None:
    # Resumes almost always put the name in the first few lines.
    first_lines = [line.strip() for line in text.splitlines()[:5] if line.strip()]
    for line in first_lines:
        if len(line) <= 60 and not EMAIL_PATTERN.search(line) and not any(
            ch.isdigit() for ch in line
        ):
            return line

    doc = nlp(text[:500])
    person_entities = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]
    return person_entities[0] if person_entities else None


@dataclass(frozen=True)
class SkillMention:
    skill: str
    start: int
    end: int


def get_nlp() -> Language:
    return _get_skill_matcher()[0]


def find_skill_mentions(text: str) -> list[SkillMention]:
    """Every taxonomy skill occurrence with character offsets, in text order."""
    nlp, matcher, case_sensitive_matcher = _get_skill_matcher()
    doc = nlp(text)

    seen: set[SkillMention] = set()
    for active_matcher in (matcher, case_sensitive_matcher):
        for match_id, start, end in active_matcher(doc):
            span = doc[start:end]
            seen.add(SkillMention(nlp.vocab.strings[match_id], span.start_char, span.end_char))
    return sorted(seen, key=lambda m: (m.start, -(m.end - m.start), m.skill))


def count_skill_mentions(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for mention in find_skill_mentions(text):
        counts[mention.skill] = counts.get(mention.skill, 0) + 1
    return counts


def extract_skills(text: str) -> list[str]:
    matched_skills = {mention.skill for mention in find_skill_mentions(text)}

    # Preserve taxonomy order for deterministic output, not spaCy match order.
    skill_order = list(SKILLS) + [
        name for name in CASE_SENSITIVE_SKILLS if name not in SKILLS
    ]
    return [name for name in skill_order if name in matched_skills]


def parse_resume_text(text: str) -> dict:
    nlp, _matcher, _case_sensitive_matcher = _get_skill_matcher()
    ordered_skills = extract_skills(text)

    return {
        "candidate_name": _extract_candidate_name(text, nlp),
        "emails": _extract_emails(text),
        "phones": _extract_phones(text),
        "years_of_experience": _extract_years_of_experience(text),
        "skills": ordered_skills,
        "skill_count": len(ordered_skills),
    }
