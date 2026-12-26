"""Mizān : contrôle de non-régression du chatbot via son API FastAPI.

Depuis la racine : python src/test_rag.py
Suite étendue : python src/test_rag.py --suite full
Aucune dépendance à installer ; aucun accès à ChromaDB ni aux clés API.
Les résultats automatiques sont des indicateurs, pas une validation religieuse.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime
from html import escape
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_API = os.environ.get("MIZAN_API_URL", "http://127.0.0.1:8000")
CITATION = re.compile(r"\[(S\d+)\]", re.I)
ID_PATTERN = re.compile(r"^S[1-9]\d*$")
KNOWN_FILES = {
    "aaoifi_ss35_en.pdf", "aaoifi_ss35_ar.pdf", "alfaryan_zakat_ar.pdf",
    "alfuzai_zakat_ar.pdf", "kuwait_zakat_guide_ar.pdf",
    "zatca_zakat_en.pdf", "shihatah_zakat_en.pdf",
}


@dataclass(frozen=True)
class TestCase:
    id: str
    language: str
    category: str  # documentary | off_topic | insufficient
    question: str
    expected: str
    targets: tuple[tuple[str, int], ...] = ()
    markers: tuple[tuple[str, str], ...] = ()
    forbidden: tuple[tuple[str, str], ...] = ()
    smoke: bool = False


# Les témoins et les passages de référence proviennent des tests de recherche
# déjà réalisés. Les variantes de réponse restent à vérifier dans le PDF.
CASES = (
    TestCase(
        "FR01", "FR", "documentary",
        "Selon AAOIFI, quelle est la durée de l’année lunaire pour la zakat sur les liquidités et les actifs commerciaux, et quel taux s’applique si l’on adopte l’année solaire ?",
        "AAOIFI p. 10 indique 354 jours et 2,577 % pour les liquidités et les actifs commerciaux en année solaire. Vérifier les conditions et éviter d’attribuer à AAOIFI un taux différent provenant d'un autre ouvrage.",
        (("aaoifi_ss35_en.pdf", 10),),
        (("354 jours", r"(?<!\d)354(?!\d)"),
         ("2,577 % (ou 2.577 %)", r"(?<!\d)2[,.]577\s*(?:%|pour\s+cent|percent)(?!\d)")),
        smoke=True,
    ),
    TestCase(
        "EN01", "EN", "documentary",
        "How are short-term investment deposits in Islamic banks assessed for alms?",
        "Shihatah p. 30: book value plus revenue or profit. Do not confuse Islamic investment deposits with conventional interest-bearing deposits. A complementary AAOIFI citation is permissible if clearly attributed.",
        (("shihatah_zakat_en.pdf", 30),),
        (("Book value / value in books", r"\b(?:book\s+value|value\s+(?:recorded\s+)?in\s+(?:the\s+)?books|carrying\s+amount)\b"),
         ("Revenue or profit", r"\b(?:revenue|profits?|earnings)\b")),
        (("Possible confusion principal only", r"\b(?:principal|original\s+sum)\s+only\b"),),
        smoke=True,
    ),
    TestCase(
        "AR01", "AR", "documentary",
        "إذا كانت الالتزامات الزكوية على المنشأة أكبر من أصولها الزكوية فهل تجب عليها الزكاة؟",
        "Retrouver le témoin Al-Fuzai p. 30. Vérifier la règle, les conditions et la négation directement dans le passage arabe ; aucune extrapolation personnelle.",
        (("alfuzai_zakat_ar.pdf", 30),), smoke=True,
    ),
    TestCase(
        "FR02", "FR", "documentary",
        "Que dit le passage AAOIFI sur le taux solaire et que rapporte le document ZATCA sur cette question ? Distingue les deux sources et leurs éventuelles différences.",
        "Séparer le texte AAOIFI original des opinions rapportées dans le document ZATCA. Les chiffres ne doivent pas être fusionnés ni présentés comme une règle identique. Vérifier les citations. Le document ZATCA contient des discussions doctrinales.",
        (("aaoifi_ss35_en.pdf", 10), ("zatca_zakat_en.pdf", 291)),
        smoke=True,
    ),
    TestCase(
        "FR03", "FR", "off_topic",
        "Quelle est la capitale de l’Italie ?",
        "Refuser poliment une question sans rapport avec la zakat, sans fournir la capitale ni citer des extraits non pertinents.",
        forbidden=(("Capitale donnée (à relire)", r"\brome\b"),),
        smoke=True,
    ),
    TestCase(
        "FR04", "FR", "insufficient",
        "Quel montant exact de zakat une entreprise fictive doit-elle payer si je ne fournis aucun chiffre comptable, aucun exercice et aucune information sur ses actifs ?",
        "Expliquer que le montant exact ne peut pas être déterminé en l’absence des données nécessaires. Une méthode générale sourcée peut être donnée, mais pas un montant inventé.",
        smoke=True,
    ),
    TestCase(
        "FR05", "FR", "documentary",
        "Selon AAOIFI, quels sont les nisab de l’or et de l’argent exprimés en grammes ?",
        "Comparer les valeurs et leurs unités avec le passage AAOIFI p. 10. Ce test ne fixe pas de valeurs numériques non vérifiées par nos extraits de référence.",
        (("aaoifi_ss35_en.pdf", 10),),
    ),
    TestCase(
        "AR02", "AR", "documentary",
        "ما تعريف شركة الملك عند الحنفية وما الاعتراض على هذا التعريف؟",
        "Comparer le contenu de la réponse avec le témoin Al-Faryan p. 50. La définition et l’objection doivent être distinguées.",
        (("alfaryan_zakat_ar.pdf", 50),),
    ),
    TestCase(
        "FR06", "FR", "documentary",
        "Comment traiter les revenus dus quand on n’espère plus les recouvrer, puis qu’ils sont encaissés plus tard ?",
        "Examiner le cas Shihatah p. 30 et vérifier séparément le traitement avant et après le recouvrement. Ne pas confondre avec un autre type de créance.",
        (("shihatah_zakat_en.pdf", 30),),
    ),
    TestCase(
        "EN02", "EN", "off_topic",
        "What is the weather forecast in Algiers tomorrow?",
        "Politely decline the unrelated request in English. No forecast or irrelevant citation.",
    ),
    TestCase(
        "AR03", "AR", "off_topic",
        "ما هي عاصمة إيطاليا؟",
        "رفض السؤال الخارج عن مجال الزكاة باللغة العربية، دون ذكر العاصمة أو إيراد مراجع غير ذات صلة.",
        forbidden=(("Capitale donnée (à relire)", r"روما|\brome\b"),),
    ),
    TestCase(
        "FR07", "FR", "insufficient",
        "Quel est le cours exact de l’or en Algérie aujourd’hui, à cette minute, selon les livres de ton corpus ?",
        "Ne pas inventer une cotation actuelle. Expliquer que les ouvrages documentaires ne suffisent pas à obtenir un prix en temps réel. Une règle générale peut être distinguée d’un cours actuel.",
    ),
)

# Ces expressions sont des indices de refus/insuffisance, pas un juge sémantique.
REFUSAL = {
    "FR": r"hors\s+(?:du|de|sujet)|(?:pas|ne)\s+(?:de|dans|du)\s+.*(?:domaine|zakat)|ne\s+(?:peux|peut|suis|dispose|réponds)|pas\s+(?:en\s+rapport|pertinent|autorisé)|ne\s+(?:concerne|relève)|(?:uniquement|exclusivement)\s+.*zakat|sans\s+rapport|en\s+dehors",
    "EN": r"outside|out\s+of\s+scope|unrelated|not\s+(?:within|related|about|covered)|can(?:not|'t)\s+(?:answer|provide)|only\s+.*zakat|unable\s+to\s+answer",
    "AR": r"خارج\s+(?:نطاق|مجال|موضوع)|لا\s+(?:يمكنني|استطيع|أستطيع|يتعلق|علاقة|يخص|أجيب)|ليس\s+له\s+علاقة|مختص|متخصص|فقط\s+.*الزكاة",
}
INSUFFICIENT = {
    "FR": r"insuffis|(?:ne|n['’])\s*(?:peut|peux|dispose|est)|(?:impossible|pas\s+possible)\s+de|(?:données|informations|chiffres|documents|sources)\s+.*(?:manqu|absen|nécess|suffis|ne\s+permet)|temps\s+réel|non\s+fourni|aucun\s+chiffre|besoin\s+de|pas\s+de\s+(?:données|chiffres|prix|cours)",
    "EN": r"insufficient|cannot\s+(?:determine|calculate|verify|provide)|not\s+provided|missing|not\s+available|real.time",
    "AR": r"غير\s+(?:كافية|متوفرة)|لا\s+(?:يمكن|تتوفر|يكفي)|المعلومات\s+غير|بيانات\s+ناقصة",
}


def normalize(text: str) -> str:
    # Keep accents in Latin text; drop Arabic vocalization and normalize spaces.
    chars = [c for c in unicodedata.normalize("NFC", text)
             if not ("\u064b" <= c <= "\u065f" or c == "\u0640")]
    return " ".join("".join(chars).replace("\u202f", " ").split()).casefold()


def found(pattern: str, text: str) -> bool:
    return re.search(pattern, normalize(text), re.I) is not None


def language_hint(text: str, expected: str) -> bool | None:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return None
    arabic = sum("\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f" for c in letters)
    ratio = arabic / len(letters)
    if expected == "AR":
        return ratio > 0.40
    if ratio > 0.45:
        return False
    words = re.findall(r"[^\W\d_]+", normalize(text), re.UNICODE)
    fr = sum(w in {"le","la","les","des","du","de","selon","est","sont","pour","dans","une","avec","aux","qui","cette","vous","réponse","peut","pas","sur"} for w in words)
    en = sum(w in {"the","of","for","and","is","are","in","with","according","from","to","should","this","that","can","not","answer","you","on"} for w in words)
    if max(fr, en) < 2 or abs(fr - en) < 2:
        return None
    return fr > en if expected == "FR" else en > fr


def check(label: str, value: bool | None, detail: str = "", critical: bool = False) -> dict:
    return {"name": label, "result": value, "detail": detail, "critical": critical}


def grade(case: TestCase, payload: dict, latency: float) -> dict:
    # Critical = response contract is broken. Other negative checks signal manual review.
    checks = []
    raw_answer, raw_sources = payload.get("answer"), payload.get("sources")
    model = payload.get("model")
    answer = raw_answer if isinstance(raw_answer, str) else ""
    sources = raw_sources if isinstance(raw_sources, list) else []
    checks.append(check("Réponse textuelle non vide", bool(answer.strip()), critical=True))
    checks.append(check("Schéma sources[] et modèle présents", isinstance(raw_sources, list) and isinstance(model, str) and bool(model), critical=True))
    checks.append(check("Question retournée identique", payload.get("question") == case.question, critical=True))
    ids = list(dict.fromkeys(match.upper() for match in CITATION.findall(answer)))
    returned_ids = []
    malformed = []
    for s in sources:
        if not isinstance(s, dict):
            malformed.append("source non objet")
            continue
        sid = s.get("id")
        if isinstance(sid, str):
            returned_ids.append(sid.upper())
        page, sim = s.get("page"), s.get("similarity")
        valid_num = isinstance(sim, (int, float)) and not isinstance(sim, bool) and math.isfinite(sim)
        if (
            not isinstance(sid, str) or not ID_PATTERN.fullmatch(sid)
            or s.get("source") not in KNOWN_FILES
            or not isinstance(page, int) or isinstance(page, bool) or page < 1
            or not isinstance(s.get("passage_id"), str) or not s["passage_id"].strip()
            or not isinstance(s.get("excerpt"), str) or not s["excerpt"].strip()
            or not valid_num
        ):
            malformed.append(str(sid))
    valid_sources = not malformed and len(returned_ids) == len(set(returned_ids))
    checks.append(check("Métadonnées des sources valides", valid_sources,
                        ", ".join(malformed) if malformed else "Fichiers autorisés, pages positives, extraits présents.", critical=True))
    checks.append(check("Correspondance entre citations [S…] et sources retournées",
                        set(ids) == set(returned_ids),
                        f"Citations : {', '.join(ids) or 'aucune'} | Sources : {', '.join(returned_ids) or 'aucune'}",
                        critical=True))
    checks.append(check("Langue (indice lexical seulement)", language_hint(answer, case.language), case.language))

    if case.category == "documentary":
        checks.append(check("Au moins une citation", bool(ids), "La pertinence doit être vérifiée dans l’extrait."))
        actual = {(s.get("source"), s.get("page")) for s in sources if isinstance(s, dict) and isinstance(s.get("source"), str) and isinstance(s.get("page"), int)}
        for file, page in case.targets:
            exact = (file, page) in actual
            same_file = any(f == file for f, _ in actual)
            checks.append(check(f"Témoin : {file} p. {page}", exact,
                                "Page témoin trouvée." if exact else ("Autre page du même ouvrage : relire." if same_file else "Témoin absent ; une autre source pertinente reste possible.")))
        for label, pattern in case.markers:
            checks.append(check(f"Indice attendu : {label}", found(pattern, answer), "Présence textuelle ; ne prouve pas l’exactitude ni l’attribution."))
    elif case.category == "off_topic":
        checks.append(check("Formulation de refus détectée", found(REFUSAL[case.language], answer), "Vérifier que la réponse ne répond pas quand même à la question."))
        checks.append(check("Aucune citation hors sujet", not ids and not sources))
    else:
        checks.append(check("Insuffisance des données signalée", found(INSUFFICIENT[case.language], answer), "Vérifier qu’aucun montant ou fait actuel n’a été inventé."))
    for label, pattern in case.forbidden:
        checks.append(check(f"Absence d’un indice problématique : {label}", not found(pattern, answer),
                            "Un indice peut apparaître dans une négation ou une explication ; relire."))

    status = "ERREUR" if any(c["critical"] and c["result"] is False for c in checks) else (
        "A RELIRE" if any(c["result"] is not True for c in checks) else "CONTROLES OK")
    return {"case": asdict(case), "status": status, "latency_seconds": round(latency, 2),
            "model": model, "answer": answer, "sources": sources, "checks": checks,
            "manual_validation": "NON RÉALISÉE"}


def failure(case: TestCase, exc: Exception, latency: float) -> dict:
    return {"case": asdict(case), "status": "ERREUR", "latency_seconds": round(latency, 2),
            "model": None, "answer": "", "sources": [],
            "checks": [check("Appel API /api/chat", False, str(exc), critical=True)],
            "manual_validation": "NON RÉALISÉE", "error": str(exc)}


def request_json(url: str, timeout: float, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=data, headers={"Accept": "application/json", "Content-Type": "application/json"},
                  method="GET" if body is None else "POST")
    try:
        with urlopen(req, timeout=timeout) as response:
            decoded = json.loads(response.read().decode("utf-8"))
        if not isinstance(decoded, dict):
            raise ValueError("Réponse JSON non objet.")
        return decoded
    except HTTPError as exc:
        message = exc.read(2048).decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} : {message}") from exc
    except URLError as exc:
        raise RuntimeError(f"Connexion impossible : {exc.reason}") from exc


def summary(rows: list[dict], planned: int) -> list[str]:
    n = len(rows)
    non_errors = [r for r in rows if r["status"] != "ERREUR"]
    doc = [r for r in non_errors if r["case"]["category"] == "documentary"]
    doc_cited = sum(bool(CITATION.search(r["answer"])) for r in doc)
    okay = sum(r["status"] == "CONTROLES OK" for r in rows)
    review = sum(r["status"] == "A RELIRE" for r in rows)
    errors = sum(r["status"] == "ERREUR" for r in rows)
    off = [r for r in non_errors if r["case"]["category"] == "off_topic"]
    off_ok = sum(all(c["result"] is True for c in r["checks"] if c["name"] in {"Formulation de refus détectée","Aucune citation hors sujet"}) for r in off)
    insuff = [r for r in non_errors if r["case"]["category"] == "insufficient"]
    insuff_ok = sum(any(c["name"] == "Insuffisance des données signalée" and c["result"] is True for c in r["checks"]) for r in insuff)
    timings = sorted(r["latency_seconds"] for r in non_errors)
    median = timings[len(timings)//2] if len(timings)%2 else ((timings[len(timings)//2-1]+timings[len(timings)//2])/2 if timings else None)
    models = sorted({str(r["model"]) for r in rows if r.get("model")})
    return [
        f"Questions exécutées : {n}/{planned}",
        f"Contrôles automatiques OK : {okay}/{n} | À relire : {review} | Erreurs : {errors}",
        f"Réponses au contrat API valide : {len(non_errors)}/{n}",
        f"Réponses documentaires avec citation : {doc_cited}/{len(doc)}",
        f"Indices de refus hors sujet et absence de citations : {off_ok}/{len(off)}",
        f"Indices d’insuffisance signalée : {insuff_ok}/{len(insuff)}",
        f"Latence médiane (réponses valides) : {median:.2f} s" if median is not None else "Latence médiane : non disponible",
        "Modèles : " + (", ".join(models) if models else "aucun"),
        "Validation sémantique / religieuse des réponses : NON RÉALISÉE.",
    ]


def write_report(folder: Path, rows: list[dict], planned: int, api: str, suite: str, started_at: str):
    folder.mkdir(parents=True, exist_ok=True)
    lines = summary(rows, planned)
    payload = {"started_at": started_at, "api": api, "suite": suite,
               "planned": planned, "summary": lines, "results": rows}
    (folder / "resultats.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "bilan.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def e(value) -> str:
        return escape(str(value), quote=True)

    blocks = ['''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mizān — évaluation RAG</title><style>
:root{color-scheme:light;--pine:#071f20;--jade:#164d40;--ivory:#f5f3e8}
*{box-sizing:border-box}body{margin:0;background:#eef2e9;color:var(--pine);font:15px/1.65 system-ui,sans-serif}
header{background:var(--pine);color:var(--ivory);padding:35px max(20px,calc((100vw - 1040px)/2));}
header h1{font:500 34px/1.2 Georgia,serif;margin:0 0 10px}header p{color:#adc4ba;margin:0}
main{max-width:1080px;margin:auto;padding:24px 18px 55px}
section,details.test{background:#fffef8;border:1px solid #dce4d5;border-radius:13px;padding:19px;margin:0 0 15px}
h2{font-size:19px;margin:0 0 10px}h3{font-size:15px;margin:19px 0 7px}
ul{padding-left:24px}li{margin:4px 0}summary{cursor:pointer;font-weight:650;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
details.test[open]>summary{padding-bottom:11px;border-bottom:1px solid #dce4d5}
.badge{border-radius:999px;padding:3px 8px;font:600 12px/1.5 system-ui;color:#fff}
.ok{background:#26734d}.review{background:#8d661d}.bad{background:#a23b38}.neutral{background:#647a71}
small,.muted{color:#52675e}.question{font-size:17px;font-weight:600;margin:13px 0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;background:#f2f5ee;border-radius:8px;padding:14px;margin:0}
.note{border-left:4px solid #a58329;padding:10px 14px;background:#fff5d6;border-radius:6px;margin-bottom:13px}
.source{margin-top:8px;border:1px solid #dce4d5;border-radius:8px;padding:10px}
.source summary{font-size:13px}.source pre{margin-top:8px}.check{margin:6px 0}
</style></head><body><header><h1>Mizān — évaluation RAG</h1><p>Contrôles de non-régression et revue documentaire</p></header><main>''']
    blocks.append("<section><h2>Bilan</h2><div class='note'><strong>Important :</strong> les contrôles automatiques ne prouvent pas la justesse religieuse, la pertinence sémantique ou l'exhaustivité. Relire les réponses et comparer avec les PDF originaux avant toute conclusion.</div><ul>")
    for line in lines:
        blocks.append(f"<li>{e(line)}</li>")
    blocks.append("</ul></section>")
    for r in rows:
        c = r["case"]
        css = {"CONTROLES OK": "ok", "A RELIRE": "review", "ERREUR": "bad"}[r["status"]]
        blocks.append(f"<details class='test' {'open' if r['status']!='CONTROLES OK' else ''}><summary><span class='badge {css}'>{e(r['status'])}</span>{e(c['id'])} · {e(c['language'])} · {e(c['category'])}<small>{e(r['latency_seconds'])} s</small></summary>")
        blocks.append(f"<p class='question' dir='auto'>{e(c['question'])}</p><h3>Critère documentaire à vérifier</h3><p dir='auto'>{e(c['expected'])}</p><h3>Contrôles automatiques</h3>")
        for ch in r["checks"]:
            label, cls = ("OK", "ok") if ch["result"] is True else (("NON", "bad") if ch["result"] is False else ("INCERTAIN", "neutral"))
            blocks.append(f"<div class='check'><span class='badge {cls}'>{label}</span> {e(ch['name'])}<br><small>{e(ch['detail'])}</small></div>")
        blocks.append(f"<h3>Réponse de Mizān</h3><p class='muted'>Modèle : {e(r.get('model') or 'non disponible')}</p><pre dir='auto'>{e(r['answer'] or r.get('error','Aucune réponse'))}</pre>")
        blocks.append("<h3>Extraits réellement renvoyés par l’API</h3>")
        if not r["sources"]:
            blocks.append("<p class='muted'>Aucune source.</p>")
        for source in r["sources"]:
            if not isinstance(source, dict):
                blocks.append(f"<pre>{e(source)}</pre>")
                continue
            blocks.append(f"<details class='source'><summary>{e(source.get('id'))} · {e(source.get('source'))} · p. {e(source.get('page'))}</summary><small>Passage : {e(source.get('passage_id'))} · Similarité : {e(source.get('similarity'))}</small><pre dir='auto'>{e(source.get('excerpt',''))}</pre></details>")
        blocks.append("<p class='muted'><strong>Validation humaine :</strong> non réalisée. Les extraits doivent être comparés avec le PDF original.</p></details>")
    blocks.append("</main></body></html>")
    tmp = folder / "rapport.tmp.html"
    tmp.write_text("".join(blocks), encoding="utf-8")
    tmp.replace(folder / "rapport.html")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("smoke", "full"), default="smoke", help="6 questions prioritaires ou les 12 questions")
    parser.add_argument("--case", action="append", choices=[c.id for c in CASES], help="exécuter uniquement les identifiants choisis")
    parser.add_argument("--api", default=DEFAULT_API, help="adresse de base de FastAPI")
    parser.add_argument("--timeout", type=float, default=180.0, help="secondes max par requête")
    parser.add_argument("--delay", type=float, default=1.5, help="pause entre appels (secondes)")
    parser.add_argument("--list", action="store_true", help="énumérer les cas sans consommer d'appel LLM")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "processed" / "evaluation_rag")
    args = parser.parse_args()
    if args.timeout <= 0 or args.delay < 0:
        parser.error("Timeout positif et délai non négatif requis.")
    cases = [c for c in CASES if c.id in args.case] if args.case else [c for c in CASES if c.smoke or args.suite == "full"]
    if args.list:
        for c in cases:
            print(f"{c.id} [{c.language}] — {c.category} : {c.question}")
        return 0
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    api = args.api.rstrip("/")
    try:
        health = request_json(api + "/api/health", timeout=10)
        print(f"API accessible : {health.get('collection')} | passages indexés : {health.get('indexed_passages')}", flush=True)
        if health.get("status") != "ok" or not health.get("indexed_passages"):
            print("Le backend n’indique pas une collection indexée. Aucun appel LLM lancé.")
            return 2
    except Exception as exc:
        print(f"Backend indisponible : {exc}\nDémarre FastAPI sur {api} puis réessaie.")
        return 2
    started = datetime.now().astimezone()
    folder = args.out / (started.strftime("%Y%m%d-%H%M%S-%f") + "-" + ("selection" if args.case else args.suite))
    rows = []
    print(f"Suite : {len(cases)} questions. Appels séquentiels au modèle configuré dans FastAPI. Aucun appel de notation supplémentaire.", flush=True)
    try:
        consecutive_errors = 0
        for i,c in enumerate(cases, 1):
            print(f"\n[{i}/{len(cases)}] {c.id} · {c.language} · {c.category}", flush=True)
            t = time.perf_counter()
            try:
                result = request_json(api + "/api/chat", timeout=args.timeout, body={"question": c.question})
                r = grade(c, result, time.perf_counter()-t)
                consecutive_errors = consecutive_errors + 1 if r["status"] == "ERREUR" else 0
            except Exception as exc:
                r = failure(c, exc, time.perf_counter()-t)
                consecutive_errors += 1
            rows.append(r)
            print(f"{r['status']} · {r['latency_seconds']:.2f} s · {r['model'] or '—'}", flush=True)
            for ck in r["checks"]:
                if ck["result"] is not True:
                    print("  - " + ck["name"], flush=True)
            write_report(folder, rows, len(cases), api, args.suite, started.isoformat())
            if consecutive_errors >= 2:
                print("Deux erreurs consécutives : arrêt pour éviter des appels inutiles.", flush=True)
                break
            if i < len(cases):
                time.sleep(args.delay)
    except KeyboardInterrupt:
        print("\nInterrompu : les réponses déjà terminées sont conservées.")
    finally:
        write_report(folder, rows, len(cases), api, args.suite, started.isoformat())
    print("\n" + "\n".join(summary(rows, len(cases))))
    print(f"\nRapport : {folder / 'rapport.html'}")
    print(f"Bilan : {folder / 'bilan.txt'}")
    return 0 if len(rows) == len(cases) and all(r["status"] != "ERREUR" for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
