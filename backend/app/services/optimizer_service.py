"""Resume optimizer: verify an AI draft against the real resume, then store it.

The model is asked to rewrite, but nothing it returns is trusted:

  Hard checks (the item falls back to the user's own wording, or is removed)
    - every bullet must quote an original bullet that exists in the resume
    - numbers in a rewrite must already appear in the resume
    - skills from the taxonomy in a rewrite must already be on the resume
    - "N years" claims must already be stated in the resume
    - titles, employers, schools, dates and certifications must appear verbatim

  Soft check (kept, but flagged for the user to review)
    - nouns and adjectives that do not appear anywhere in the resume, such as
      "scalable", are listed as "new wording"
"""

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.analysis import Analysis
from app.models.llm_usage import LlmUsage
from app.models.optimized_resume import OptimizedResume
from app.models.resume import Resume
from app.schemas.optimizer import OptimizedContent
from app.services import llm_service
from app.services.resume_quality import extract_bullets
from app.services.resume_structure import parse_structure
from app.services.skill_extractor import find_skill_mentions, get_nlp

USAGE_KIND = "optimize"
RATE_WINDOW = timedelta(hours=1)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
YEARS_CLAIM = re.compile(r"\b(\d{1,2})\s*\+?\s*years?\b", re.IGNORECASE)
LINK = re.compile(
    r"(?:https?://|www\.)\S+|(?:linkedin|github|gitlab)\.com/\S+", re.IGNORECASE
)
DATE_TOKEN = re.compile(r"(?:19|20)\d{2}|present|current|ongoing", re.IGNORECASE)
MIN_SOURCE_WORDS = 3
MAX_NEW_TERMS = 5
MAX_SKILLS = 25
MAX_LINKS = 4
FLAGGED_POS = {"NOUN", "PROPN", "ADJ"}
ROLE_VERBS = frozenset(
    """
    led lead leading managed manage managing owned directed spearheaded architected headed
    founded oversaw supervised mentored championed
    """.split()
)


class OptimizeRateLimitError(Exception):
    """Too many optimizer runs in the last hour."""


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def _numbers(text: str) -> set[str]:
    return {match.replace(",", "") for match in NUMBER.findall(text)}


@dataclass
class ResumeFacts:
    text: str
    normalized: str
    numbers: set[str]
    skills: set[str]
    year_claims: set[str]
    vocabulary: set[str]
    bullets: list[str] = field(default_factory=list)
    summary: str = ""

    def contains(self, value: str) -> bool:
        needle = _norm(value)
        return bool(needle) and f" {needle} " in f" {self.normalized} "


def build_facts(text: str, parsed_data: dict) -> ResumeFacts:
    structure = parse_structure(text)
    body = "\n".join(
        structure.sections[name] for name in ("experience", "projects") if name in structure.sections
    )
    doc = get_nlp()(text)
    vocabulary = {t.lemma_.lower() for t in doc if t.is_alpha} | {
        t.text.lower() for t in doc if t.is_alpha
    }
    return ResumeFacts(
        text=text,
        normalized=_norm(text),
        numbers=_numbers(text),
        skills=set(parsed_data.get("skills", [])) | {m.skill for m in find_skill_mentions(text)},
        year_claims={m for m in YEARS_CLAIM.findall(text)},
        vocabulary=vocabulary,
        bullets=extract_bullets(body),
        summary=" ".join(structure.sections.get("summary", "").split()),
    )


def check_claims(text: str, facts: ResumeFacts) -> list[str]:
    """Reasons a rewritten text adds something the resume does not support."""
    problems = []
    extra_numbers = sorted(_numbers(text) - facts.numbers)
    if extra_numbers:
        problems.append(f"adds the number {', '.join(extra_numbers)}")
    extra_skills = sorted({m.skill for m in find_skill_mentions(text)} - facts.skills)
    if extra_skills:
        problems.append(f"mentions {', '.join(extra_skills)}, which is not on your resume")
    extra_years = sorted(set(YEARS_CLAIM.findall(text)) - facts.year_claims)
    if extra_years:
        problems.append(f"claims {extra_years[0]} years of experience")
    return problems


def new_terms(text: str, facts: ResumeFacts) -> list[str]:
    found: list[str] = []
    for token in get_nlp()(text):
        if token.pos_ not in FLAGGED_POS or token.is_stop or not token.is_alpha:
            continue
        if len(token.text) < 4:
            continue
        if token.lemma_.lower() in facts.vocabulary or token.text.lower() in facts.vocabulary:
            continue
        word = token.text.lower()
        if word not in found:
            found.append(word)
    return found[:MAX_NEW_TERMS]


def role_claims(text: str, reference: str) -> list[str]:
    """Leadership or ownership verbs the rewrite uses but the original did not.

    These add no new noun, number or skill, so the other checks cannot see them,
    yet "Led the build of X" is a stronger claim than "Built X".
    """
    used = set(re.findall(r"[a-z]+", text.lower())) & ROLE_VERBS
    had = set(re.findall(r"[a-z]+", reference.lower()))
    return [f"{verb} (role claim)" for verb in sorted(used - had)]


@dataclass
class _Counts:
    dropped_bullets: int = 0
    reverted: int = 0
    flagged: int = 0
    dropped_entries: int = 0
    cleared_fields: int = 0
    summary_reverted: bool = False


def _full_original(quote: str, facts: ResumeFacts) -> str:
    """The complete original bullet that contains `quote` (or the quote itself)."""
    needle = _norm(quote)
    for bullet in facts.bullets:
        if needle in _norm(bullet):
            return bullet
    return quote.strip()


def _process_bullets(raw: list[dict], facts: ResumeFacts, counts: _Counts) -> list[dict]:
    result = []
    for item in raw:
        quote = item["source_quote"].strip()
        if len(_norm(quote).split()) < MIN_SOURCE_WORDS or not facts.contains(quote):
            counts.dropped_bullets += 1
            continue

        original = _full_original(quote, facts)
        text = " ".join(item["text"].split())
        problems = check_claims(text, facts) if text else ["is empty"]
        if problems:
            counts.reverted += 1
            result.append(
                {"text": original, "original": original, "status": "kept_original", "new_terms": []}
            )
            continue

        terms = (new_terms(text, facts) + role_claims(text, original))[: MAX_NEW_TERMS + 2]
        counts.flagged += 1 if terms else 0
        unchanged = _norm(text) == _norm(original)
        result.append(
            {
                "text": text,
                "original": original,
                "status": "kept_original" if unchanged else "optimized",
                "new_terms": terms,
            }
        )
    return result


def _clean_field(value: str, facts: ResumeFacts, counts: _Counts) -> str:
    value = value.strip()
    if value and not facts.contains(value):
        counts.cleared_fields += 1
        return ""
    return value


def _clean_date(value: str, facts: ResumeFacts, counts: _Counts) -> str:
    """A date field must be in the resume and must actually contain a date."""
    value = value.strip()
    if value and (not DATE_TOKEN.search(value) or not facts.contains(value)):
        counts.cleared_fields += 1
        return ""
    return value


def _build_header(text: str, parsed_data: dict) -> dict:
    links: list[str] = []
    for match in LINK.findall(text):
        link = match.rstrip(".,;)")
        if link.lower() not in {existing.lower() for existing in links}:
            links.append(link)
    return {
        "name": parsed_data.get("candidate_name"),
        "email": (parsed_data.get("emails") or [None])[0],
        "phone": (parsed_data.get("phones") or [None])[0],
        "links": links[:MAX_LINKS],
    }


def _summary(draft_summary: str, facts: ResumeFacts, counts: _Counts) -> tuple[str, list[str]]:
    text = " ".join(draft_summary.split())
    problems = check_claims(text, facts) if text else []
    if not text or problems:
        counts.summary_reverted = bool(text)
        return facts.summary, []
    return text, (new_terms(text, facts) + role_claims(text, facts.summary or facts.text))[
        : MAX_NEW_TERMS + 2
    ]


def _skills(raw: list[str], facts: ResumeFacts) -> list[str]:
    seen: set[str] = set()
    kept = []
    for skill in raw:
        skill = skill.strip()
        key = skill.lower()
        if skill and key not in seen and facts.contains(skill):
            seen.add(key)
            kept.append(skill)
    return kept[:MAX_SKILLS]


def verify_draft(draft: dict, resume_text: str, parsed_data: dict) -> tuple[dict, dict]:
    """Return (content, report). `content` matches OptimizedContent."""
    facts = build_facts(resume_text, parsed_data)
    counts = _Counts()

    experience = []
    for entry in draft["experience"]:
        if not entry["title"].strip() or not facts.contains(entry["title"]):
            counts.dropped_entries += 1
            continue
        experience.append(
            {
                "title": entry["title"].strip(),
                "organization": _clean_field(entry["organization"], facts, counts),
                "dates": _clean_date(entry["dates"], facts, counts),
                "bullets": _process_bullets(entry["bullets"], facts, counts),
            }
        )

    projects = []
    for entry in draft["projects"]:
        if not entry["name"].strip() or not facts.contains(entry["name"]):
            counts.dropped_entries += 1
            continue
        projects.append(
            {
                "name": entry["name"].strip(),
                "technologies": _clean_field(entry["technologies"], facts, counts),
                "bullets": _process_bullets(entry["bullets"], facts, counts),
            }
        )

    education = []
    for entry in draft["education"]:
        if not entry["degree"].strip() or not facts.contains(entry["degree"]):
            counts.dropped_entries += 1
            continue
        education.append(
            {
                "degree": entry["degree"].strip(),
                "institution": _clean_field(entry["institution"], facts, counts),
                "dates": _clean_date(entry["dates"], facts, counts),
                "details": _clean_field(entry["details"], facts, counts),
            }
        )

    summary, summary_terms = _summary(draft["summary"], facts, counts)
    content = {
        "header": _build_header(resume_text, parsed_data),
        "summary": summary,
        "summary_new_terms": summary_terms,
        "skills": _skills(draft["skills"], facts),
        "experience": experience,
        "projects": projects,
        "education": education,
        "certifications": [c.strip() for c in draft["certifications"] if facts.contains(c)],
    }

    flagged = counts.flagged + (1 if summary_terms else 0)
    return OptimizedContent.model_validate(content).model_dump(), _report(counts, flagged)


def _report(counts: _Counts, flagged: int) -> dict:
    notes = []
    if counts.reverted or counts.summary_reverted:
        parts = []
        if counts.reverted:
            parts.append(f"{counts.reverted} bullet(s)")
        if counts.summary_reverted:
            parts.append("the summary")
        notes.append(
            f"{' and '.join(parts)} kept in your original wording because the rewrite added "
            "numbers, skills or year claims that are not in your resume."
        )
    if counts.dropped_bullets:
        notes.append(
            f"{counts.dropped_bullets} rewritten bullet(s) were removed because they could not "
            "be matched to a bullet in your resume."
        )
    if counts.dropped_entries:
        notes.append(
            f"{counts.dropped_entries} entry(ies) were removed because their title was not found "
            "in your resume."
        )
    if counts.cleared_fields:
        notes.append(
            f"{counts.cleared_fields} field(s) such as an employer or date were left blank because "
            "they did not match your resume."
        )
    if flagged:
        notes.append(
            f"{flagged} item(s) contain new wording (marked below). Check that each is true "
            "before you send the resume."
        )
    if not notes:
        notes.append("Every item was matched to your resume.")
    return {
        "notes": notes,
        "dropped": counts.dropped_bullets + counts.dropped_entries,
        "reverted": counts.reverted + (1 if counts.summary_reverted else 0),
        "flagged": flagged,
    }


def get_optimized(db: Session, analysis_id: uuid.UUID) -> OptimizedResume | None:
    return db.query(OptimizedResume).filter(OptimizedResume.analysis_id == analysis_id).first()


def _check_rate_limit(db: Session, user_id: uuid.UUID) -> None:
    since = datetime.now(timezone.utc) - RATE_WINDOW
    used = (
        db.query(func.count(LlmUsage.id))
        .filter(
            LlmUsage.user_id == user_id,
            LlmUsage.kind == USAGE_KIND,
            LlmUsage.created_at >= since,
        )
        .scalar()
    )
    if used >= settings.optimize_max_per_hour:
        raise OptimizeRateLimitError


def generate(db: Session, *, analysis: Analysis, user_id: uuid.UUID) -> OptimizedResume:
    _check_rate_limit(db, user_id)
    resume = db.get(Resume, analysis.resume_id)

    result = llm_service.generate_optimized_draft(
        resume_text=resume.extracted_text,
        job_title=analysis.job_title,
        job_description=analysis.job_description,
        analysis=analysis.breakdown,
    )
    content, report = verify_draft(result["draft"], resume.extracted_text, resume.parsed_data)

    db.add(LlmUsage(user_id=user_id, kind=USAGE_KIND))
    row = get_optimized(db, analysis.id)
    if row is None:
        row = OptimizedResume(analysis_id=analysis.id, user_id=user_id, template="classic")
        db.add(row)
    row.content = content
    row.report = report
    row.edited = False
    db.commit()
    db.refresh(row)
    return row


def save_edits(db: Session, row: OptimizedResume, content: dict, template: str) -> OptimizedResume:
    row.content = content
    row.template = template
    row.edited = True
    db.commit()
    db.refresh(row)
    return row


def delete(db: Session, row: OptimizedResume) -> None:
    db.delete(row)
    db.commit()
