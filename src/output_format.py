"""MIZAN OUTPUT FORMAT - canonical citation delimiters and language cues.

No dependency or network call. Do not synthesize missing references.
"""
import re
import unicodedata

_CITATION_GROUP = re.compile(
    r"[\[【［]\s*(S\d+(?:\s*[,;،]\s*S\d+)*)\s*[\]】］]",
    re.IGNORECASE,
)
_FR = set("que quel quelle quelles quels comment pourquoi quand combien est sont une un des les dans avec pour selon calculer taux année solaire zakat doit peut doivent sur pas du aux ce cette ces".split())
_EN = set("what which how why when where can could should is are was were does do did the an a and of in on for from with by to about assessed deposits investment banks alms weather forecast".split())


def normalize_citations(answer):
    """Map known citation bracket variants to the existing [S1] format."""
    def replace(match):
        refs = re.findall(r"S\d+", match.group(1), re.IGNORECASE)
        return "".join("[" + ref.upper() + "]" for ref in refs)
    return _CITATION_GROUP.sub(replace, answer)


def detect_question_language(question):
    # Prefer Arabic script only when it is a substantial part of the question,
    # not just a cited Arabic title in a French/English question.
    letters = [c for c in question if c.isalpha()]
    arabic = sum("\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f" for c in letters)
    if letters and arabic / len(letters) >= .40:
        return "Arabic"
    words = set(re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", question.casefold())))
    fr, en = len(words & _FR), len(words & _EN)
    if fr >= 2 and fr > en:
        return "French"
    if en >= 2 and en > fr:
        return "English"
    return None


def language_instruction(question):
    target = detect_question_language(question)
    instruction = (
        f"RESPONSE LANGUAGE: {target}. Write all answer prose in {target}."
        if target else "RESPONSE LANGUAGE: use the language of the question, not the retrieved sources."
    )
    return instruction + (
        " The documentary context may be in another language. "
        "Citations must use the exact ASCII format [S1], [S2], etc. "
        "Answer the requested subject only. Do not add rules for different financial products, "
        "unrequested rates or deductions unless essential and supported by the cited passage. "
        "When refusing an unrelated request, explicitly state that the assistant is limited to Zakat. "
        "If the available documents lack requested facts, explicitly say the documentary information is insufficient."
    )
