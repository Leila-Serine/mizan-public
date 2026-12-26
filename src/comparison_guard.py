"""MIZAN COMPARISON GUARD - separate named calendar sources, fail safely.

Only applies to calendar questions explicitly naming at least two sources.
Does not alter the original retriever, sources, page numbers or other RAG cases.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import json
import logging
import re
import unicodedata

from model_router import create_completion
from source_aware import requested_sources, calendar_profile, lexical_evidence

log = logging.getLogger("mizan.comparison")
CITATION = re.compile(r"\[(S\d+)\]")
PERCENT = re.compile(r"(?<!\d)(\d+(?:[.,٫]\d+)?)\s*[%٪]")


def language(question):
    if re.search(r"[\u0600-\u06ff]", question):
        return "ar"
    q = question.casefold()
    if re.search(r"\b(que|quel|quelle|quels|quelles|dit|taux|année|ann[eé]es?|solaire|comparez|distingue|entre|selon|des|les|rapporte)\b", q):
        return "fr"
    return "en"


LABELS = {
    "fr": {
        "intro": "Je ne dispose pas d'une synthèse suffisamment fiable pour comparer ces ouvrages. Voici les extraits documentaires pertinents, séparés par ouvrage et reproduits dans leur langue originale.",
        "missing": "Aucun extrait suffisamment ciblé n'a été retrouvé dans cet ouvrage.",
        "note": "Ces extraits peuvent présenter des opinions rapportées par l'ouvrage. Ils ne constituent pas une règle commune ni une fatwa.",
    },
    "en": {
        "intro": "I cannot provide a sufficiently supported synthesis of these works. Here are the relevant documentary excerpts, grouped by source and preserved in their original language.",
        "missing": "No sufficiently focused excerpt was retrieved from this work.",
        "note": "These excerpts may report the views of other authors. They do not establish a single common rule or a fatwa.",
    },
    "ar": {
        "intro": "لا أستطيع تقديم مقارنة موثوقة بما يكفي بين هذه المراجع. فيما يلي المقاطع الوثائقية ذات الصلة، مرتبة حسب المصدر ومحفوظة بلغتها الأصلية.",
        "missing": "لم يتم العثور على مقطع وثائقي محدد بما يكفي من هذا المرجع.",
        "note": "قد تنقل هذه المقاطع آراء جهات أخرى، ولا تمثل حكماً موحداً أو فتوى.",
    },
}


def percentages(text):
    # A decimal comma and a decimal dot express the same number. Normalize
    # Arabic-Indic digits, but do not round or substitute any numerical value.
    out = set()
    text = unicodedata.normalize("NFKC", text)
    for match in PERCENT.finditer(text):
        value = match.group(1).replace(",", ".").replace("٫", ".")
        value = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value)
        try:
            out.add(Decimal(value))
        except InvalidOperation:
            continue
    return out


def groups_for(question, sources):
    groups = requested_sources(question)
    profile = calendar_profile(question)
    if len(groups) < 2 or profile is None:
        return None
    # The retriever already orders the passages. Only direct lexical
    # matches are included in the comparison evidence.
    blocks = []
    for label, filenames in groups:
        matches = [
            item for item in sources.values()
            if item["source"] in filenames
            and lexical_evidence(item["excerpt"], profile)[0]
        ]
        blocks.append((label, matches[:3]))
    return blocks


def extractive_result(question, blocks):
    """Return exact excerpts when synthesis cannot be validated, not a fatwa."""
    lang = LABELS[language(question)]
    pieces = [lang["intro"]]
    cited = []
    for label, records in blocks:
        pieces.append(f"### {label}")
        if not records:
            pieces.append(lang["missing"])
            continue
        for item in records:
            excerpt = item["excerpt"].strip()
            # Keep each original passage intact rather than extracting a
            # sentence that might omit a condition or its attribution.
            quote = "\n".join("> " + line for line in excerpt.splitlines())
            pieces.append(f'{item["source"]} · PDF {item["page"]} [{item["id"]}]\n\n{quote}')
            cited.append(item)
    pieces.append(lang["note"])
    return {"question": question, "answer": "\n\n".join(pieces),
            "sources": cited, "model": "mizan/extraits-documentaires"}


def parse_sections(content, blocks):
    if not isinstance(content, str):
        raise ValueError("Format de synthese non reconnu.")
    content = content.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content, flags=re.I | re.S)
    if fence:
        content = fence.group(1)
    obj = json.loads(content)
    if not isinstance(obj, dict) or set(obj) != {"sections"} or not isinstance(obj["sections"], list):
        raise ValueError("Format de synthese non reconnu.")
    if len(obj["sections"]) != len(blocks):
        raise ValueError("Toutes les sources demandees doivent etre traitees.")
    by_label = {}
    for section in obj["sections"]:
        if not isinstance(section, dict) or set(section) != {"authority", "answer"}:
            raise ValueError("Section de synthese invalide.")
        label = section["authority"]
        if not isinstance(label, str) or label in by_label:
            raise ValueError("Source absente, invalide ou dupliquee.")
        by_label[label] = section["answer"]

    parts, cited, seen = [], [], set()
    for label, records in blocks:
        body = by_label.get(label)
        if not isinstance(body, str) or not body.strip():
            raise ValueError("Section documentaire absente.")
        allowed = {r["id"]: r for r in records}
        ids = list(dict.fromkeys(CITATION.findall(body)))
        if not ids or any(i not in allowed for i in ids):
            raise ValueError("Citation absente ou issue d'un autre ouvrage.")
        # Every substantive paragraph needs a citation from its own source.
        for paragraph in re.split(r"\n\s*\n", body.strip()):
            if paragraph.strip() and not CITATION.search(paragraph):
                raise ValueError("Paragraphe sans citation.")
            local_ids = CITATION.findall(paragraph)
            if any(i not in allowed for i in local_ids):
                raise ValueError("Citation d'un autre ouvrage.")
            supported = set().union(*(percentages(allowed[i]["excerpt"]) for i in local_ids))
            if not percentages(paragraph).issubset(supported):
                raise ValueError("Taux numerique absent des extraits cites.")
        # A named section must not masquerade as a section for another
        # authority. Heading is constructed locally from source metadata.
        if re.search(r"(?m)^\s*#{1,6}\s+", body):
            raise ValueError("Titre de section non autorise dans le texte.")
        parts.append(f"### {label}\n\n{body.strip()}")
        for ident in ids:
            if ident not in seen:
                cited.append(allowed[ident])
                seen.add(ident)
    return "\n\n".join(parts), cited


def maybe_compare(question, sources, client, model, system_prompt):
    blocks = groups_for(question, sources)
    if blocks is None:
        return None  # Existing RAG handles all other questions unchanged.

    if any(not records for _, records in blocks):
        log.warning("Mizan: comparaison avec preuve directe manquante; extraits locaux.")
        return extractive_result(question, blocks)

    evidence = []
    for label, records in blocks:
        evidence.append(
            f"AUTHORIZED SECTION {label}\n" +
            "\n\n".join(f'[{r["id"]}] Actual PDF: {r["source"]}, page {r["page"]}\n{r["excerpt"]}' for r in records)
        )
    instructions = """
SOURCE-SCOPED COMPARISON (mandatory format):
Return one JSON object only: {"sections":[{"authority":"EXACT LABEL","answer":"text with [S1] citations"}]}.
Produce exactly one section for each AUTHORIZED SECTION label, in that order.
For a section, use ONLY the passages under its own label. Cite only those
passages. All substantive paragraphs must include citations. Never cite a
different section or introduce any percentage not literally supported by
the citations in that paragraph. Keep the original numerical precision.
Write in the user's language, short and clear. Do not add markdown headings
inside the answer field (the application adds them). Do not add an overall
conclusion, bibliography or extra section.
Describe what the original document explicitly says. A document quoting
or interpreting another source is secondary evidence: write "the document
reports/attributes..." rather than replacing that other source's actual
text with the quotation. If the document discusses multiple opinions,
describe them as reported opinions, not the publisher's official rule.
Do not claim an original document distinguishes conditions or rates unless
its own cited passage explicitly makes that distinction. Do not merge
different opinions. If a specific claim is not supported, omit it.
"""
    try:
        response = create_completion(
            client, model=model,
            messages=[
                {"role": "system", "content": system_prompt + "\n" + instructions},
                {"role": "user", "content": "Documentary evidence, grouped by source:\n\n"
                 + "\n\n".join(evidence) + "\n\nQuestion:\n" + question},
            ],
            temperature=0.1, max_tokens=4096,
        )
        answer, cited = parse_sections(response.choices[0].message.content, blocks)
        return {"question": question, "answer": answer, "sources": cited,
                "model": response.model}
    except (ValueError, RuntimeError, TypeError, KeyError, AttributeError) as exc:
        # Avoid logging potentially sensitive prompts or raw model output.
        log.warning("Mizan: synthese comparative rejetee (%s); extraits locaux.", type(exc).__name__)
        return extractive_result(question, blocks)
