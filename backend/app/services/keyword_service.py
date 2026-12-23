"""Job-description keyword coverage, beyond the curated skill list.

Takes the most frequent nouns in the posting (minus filler words that appear in
every job ad) and checks whether the resume uses the same word, compared by
lemma so "microservice" matches "microservices". This is a lexical check, not a
semantic one.
"""

from collections import Counter

from app.services.job_requirements import classify_lines, is_optional_at
from app.services.skill_extractor import find_skill_mentions, get_nlp

MAX_KEYWORDS = 20
PLACE_ENTITIES = frozenset({"GPE", "LOC"})
MIN_KEYWORDS_FOR_SCORE = 5
MAX_CHARS = 20000

GENERIC_WORDS = frozenset(
    """
    experience year team work role job position company candidate ability skill knowledge
    requirement responsibility opportunity environment business solution project strong
    plus bonus benefit salary location time day week month people person member level
    field degree bachelor master preference understanding use way part need order support
    detail client customer process industry organization organisation department
    application familiarity proficiency expertise background qualification education
    success growth culture mission vision value employee manager lead leader result
    quality communication collaboration problem goal plan feature product service system
    tool technology development something anything everything someone looking join
    engineer engineering developer software role building hybrid remote onsite site
    """.split()
)


def _is_generic(lemma: str, text: str) -> bool:
    candidates = {lemma, text, lemma.rstrip("s"), text.rstrip("s")}
    return not candidates.isdisjoint(GENERIC_WORDS)


def extract_job_keywords(
    job_text: str, limit: int = MAX_KEYWORDS, *, skip_optional: bool = False
) -> list[str]:
    """Frequent non-skill nouns from the posting.

    Tokens inside a taxonomy skill match (for example "REST" in "REST APIs") are
    skipped: those are already measured by the skill score. Place names are skipped
    too, and with `skip_optional` so are words that only occur on "nice to have" lines.
    """
    text = job_text[:MAX_CHARS]
    doc = get_nlp()(text)
    skill_spans = [(m.start, m.end) for m in find_skill_mentions(text)]
    lines = classify_lines(text) if skip_optional else []
    line_starts = [line.start for line in lines]
    counts: Counter[str] = Counter()
    first_seen: dict[str, int] = {}

    for token in doc:
        if token.pos_ not in {"NOUN", "PROPN"} or token.is_stop or not token.is_alpha:
            continue
        if len(token.text) < 3 or token.ent_type_ in PLACE_ENTITIES:
            continue
        if skip_optional and is_optional_at(lines, token.idx, line_starts):
            continue
        token_end = token.idx + len(token.text)
        if any(start <= token.idx and token_end <= end for start, end in skill_spans):
            continue
        lemma = token.lemma_.lower()
        if _is_generic(lemma, token.text.lower()):
            continue
        counts[lemma] += 1
        first_seen.setdefault(lemma, token.i)

    ranked = sorted(counts, key=lambda lemma: (-counts[lemma], first_seen[lemma]))
    return ranked[:limit]


def keyword_coverage(job_text: str, resume_text: str) -> dict:
    """Required (non-optional) non-skill keywords of the posting found in the resume."""
    keywords = extract_job_keywords(job_text, skip_optional=True)
    resume_doc = get_nlp()(resume_text[:MAX_CHARS])
    resume_words = {t.lemma_.lower() for t in resume_doc if t.is_alpha} | {
        t.text.lower() for t in resume_doc if t.is_alpha
    }

    matched = [word for word in keywords if word in resume_words]
    missing = [word for word in keywords if word not in resume_words]
    score = len(matched) / len(keywords) if len(keywords) >= MIN_KEYWORDS_FOR_SCORE else None

    return {
        "score": None if score is None else round(score, 3),
        "total": len(keywords),
        "matched": matched,
        "missing": missing,
    }
