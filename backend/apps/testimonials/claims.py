"""No marks, ranks or achievement claims in testimonials (owner decision T8).

The server looks for words, phrases and number patterns that usually state a
mark, a rank or position, a percentage, an exam selection, a prize or an
award, in the wording and the anonymous label. A
match is a *flag for review*, not proof of a claim (owner clarification,
2026-12-22): flagged wording can still be saved, with a warning. At
publication the second person must always confirm that the wording has no
such claim, and must explain any flag; so removing a keyword never bypasses
the review. Nothing here rewrites the wording (T5).
"""

from __future__ import annotations

import re

_WORDS = (
    r"marks?",
    r"scor(?:e|es|ed|ing)",
    r"rank(?:s|ed|er|ers|ing)?",
    r"toppers?",
    r"topped",
    r"c?gpa",
    r"grade\s+points?",
    r"percent(?:age|ile)?",
    r"distinctions?",
    r"medals?",
    r"merit",
    r"all[\s-]+india",
    r"(?:state|district|school|class|mandal)[\s-]+(?:first|1st|topper)",
    r"(?:first|1st|second|2nd|third|3rd)[\s-]+(?:place|position|rank)",
)
_PATTERNS = (
    re.compile(r"\b(?:" + "|".join(_WORDS) + r")\b", re.IGNORECASE),
    re.compile(r"\bAIR\b"),  # All India Rank (capitals only: "air" is an ordinary word)
    re.compile(r"\d+(?:\.\d+)?\s*%"),  # 95%, 99.5 %
    re.compile(r"\b\d+(?:\.\d+)?\s*/\s*\d+\b"),  # 98/100, 9.8/10
    re.compile(r"\bout\s+of\s+\d+", re.IGNORECASE),  # 590 out of 600
    # Stage 5-4 follow-up (owner request, 2026-12-23): clear position, selection,
    # prize and grade claims written without the words above. Each needs a
    # specific context, so ordinary words ("first time", "top floor", "cleared
    # my doubts", "my first class") are not flagged.
    re.compile(
        # came first in class, stood second in the district, top in my school
        r"\b(?:first|1st|second|2nd|third|3rd|top|highest|number\s+one|no\.?\s?1)\s+in\s+"
        r"(?:(?:my|the|our|his|her|their)\s+)?(?:whole\s+|entire\s+)?"
        r"(?:class|section|batch|school|college|district|mandal|state|country|india|"
        r"exams?|examinations?|boards?|board\s+exams?|olympiad|competition)\b",
        re.IGNORECASE,
    ),
    re.compile(  # top of the class, top of my school
        r"\btop\s+of\s+(?:my|the|our|his|her|their)\s+"
        r"(?:class|section|batch|school|college|district|mandal|state)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\btop\s+(?:\d+|three|five|ten|twenty|fifty|hundred)\b", re.IGNORECASE),  # top 10
    re.compile(  # cracked JEE, cleared NEET, selected for the Olympiad, qualified for IIT
        r"\b(?:cracked|cleared|qualified|selected|got\s+(?:a\s+)?seat|got\s+into|admitted)\b"
        r"(?:\s+\w+){0,3}?\s+(?:jee|neet|eamcet|eapcet|ntse|kvpy|nmms|olympiads?|iits?|nits?|aiims|"
        r"entrance)\b",
        re.IGNORECASE,
    ),
    re.compile(  # won first prize, received a scholarship, got an award
        r"\b(?:won|win|wins|winning|received|got|secured|awarded)\s+(?:(?:a|an|the)\s+)?"
        r"(?:(?:first|1st|second|2nd|third|3rd|gold|silver|bronze|state|national|district)\s+)?"
        r"(?:prizes?|awards?|trophy|trophies|scholarships?|olympiads?|competitions?|contests?)\b",
        re.IGNORECASE,
    ),
    re.compile(  # A1 grade, grade A+, first division, centum, cent per cent
        r"(?<!\w)(?:A1|A2|A\+|O)\s+grade\b|\bgrade\s+(?:A1|A2|A\+|O)(?!\w)|"
        r"\bfirst\s+division\b|\bcentum\b|\bcent\s*per\s*cent\b|\bfull\s+marks\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bgot\s+\d{2,3}\s+in\s+\w+", re.IGNORECASE),  # got 98 in maths
)
#: Shown wherever flagged wording appears (owner wording, 2026-12-22).
WARNING = "Possible marks, ranks or achievement claim — review required."
MESSAGE = (
    "Testimonials cannot mention marks, ranks, percentages or other achievement "
    "claims (decision T8). Found: {found}. Ask the person about this wording; "
    "do not change it without their approval."
)


def found_claims(text: str) -> list[str]:
    """The words or patterns that look like a claim, in order, without repeats."""
    found: list[str] = []
    for pattern in _PATTERNS:
        for match in pattern.finditer(text or ""):
            value = " ".join(match.group(0).split())[:40]
            if value.lower() not in (f.lower() for f in found):
                found.append(value)
    return found[:5]


def claim_message(text: str) -> str | None:
    found = found_claims(text)
    if not found:
        return None
    return MESSAGE.format(found=", ".join(f"“{value}”" for value in found))
