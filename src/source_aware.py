"""Recherche documentaire équilibrée par ouvrage explicitement demandé.

Conserve le retriever d'origine pour les questions sans référence explicite.
Pour les comparaisons nommées, réutilise le même embedding et la collection
zakat_v1, sans réindexation. Les meilleurs passages de chaque ouvrage
demandé obtiennent des places réservées dans le Top-K.
"""
from __future__ import annotations

import re
import unicodedata
import numpy as np
from retriever import collection, model, retrieve as original_retrieve

# Groupes d'ouvrages du corpus. Les alias ne sont détectés que si le nom
# de l'ouvrage/autorité est explicitement écrit dans la question.
AUTHORITIES = (
    ("AAOIFI", (
        r"\baaoifi\b", r"\bss\s*35\b",
        r"accounting and auditing organization for islamic financial institutions",
        r"أيوفي", r"ايوفي", r"أيوفى", r"ه[يئ]ئة المحاسبة والمراجعة للمؤسسات المالية الإسلامية",
    ), ("aaoifi_ss35_en.pdf", "aaoifi_ss35_ar.pdf")),
    ("ZATCA", (
        r"\bzatca\b", r"هيئة الزكاة والضريبة والجمارك",
    ), ("zatca_zakat_en.pdf",)),
    ("Shihatah", (
        r"\b(?:shihatah|shihata|shehata|shehatah)\b", r"شحاتة",
    ), ("shihatah_zakat_en.pdf",)),
    ("Al-Fuzai", (
        r"\bal[\s_-]*fuzai\b",
    ), ("alfuzai_zakat_ar.pdf",)),
    ("Al-Faryan", (
        r"\bal[\s_-]*faryan\b",
    ), ("alfaryan_zakat_ar.pdf",)),
    ("Kuwait Zakat House", (
        r"\bkuwait\s+zakat\s+house\b", r"\b(?:guide|maison)\s+(?:de\s+la\s+zakat\s+du\s+)?kowe[iï]t\b",
        r"بيت الزكاة الكويتي",
    ), ("kuwait_zakat_guide_ar.pdf",)),
)


def requested_sources(question: str):
    text = unicodedata.normalize("NFC", question).casefold()
    # Retirer les vocalisations et le tatweel, pas les lettres.
    text = re.sub(r"[\u064b-\u065f\u0640]", "", text)
    return [
        (authority, filenames) for authority, aliases, filenames in AUTHORITIES
        if any(re.search(alias, text, re.IGNORECASE) for alias in aliases)
    ]


def rows(result):
    return [
        {"id": id_, "document": doc, "metadata": meta, "distance": distance}
        for id_, doc, meta, distance in zip(
            result["ids"][0], result["documents"][0],
            result["metadatas"][0], result["distances"][0]
        )
    ]


def query(vector, n, where=None):
    args = {
        "query_embeddings": vector,
        "n_results": n,
        "include": ["documents", "metadatas", "distances"],
    }
    if where is not None:
        args["where"] = where
    return rows(collection.query(**args))


def _legacy_retrieve(question, top_k=15):
    """Même contrat que retriever.retrieve(), avec réserve par ouvrage nommé."""
    question = question.strip()
    if not question:
        raise ValueError("La question est vide.")
    groups = requested_sources(question)
    if not groups:
        return original_retrieve(question, top_k=top_k)

    n = min(max(1, int(top_k)), collection.count())
    if n < 1:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    # Un seul encodage de la question, réutilisé pour toutes les recherches.
    vector = model.encode(
        ["query: " + question], normalize_embeddings=True
    ).tolist()
    global_results = query(vector, n)

    quota = min(4, max(1, n // len(groups)))
    pools = []
    for _, files in groups:
        where = {"source": files[0]} if len(files) == 1 else {"source": {"$in": list(files)}}
        pools.append(query(vector, min(n, quota), where=where))

    selected = []
    seen = set()
    def add(row):
        if row["id"] not in seen and len(selected) < n:
            seen.add(row["id"])
            selected.append(row)

    # Intercaler les résultats des autorités pour ne pas noyer une référence.
    for index in range(quota):
        for pool in pools:
            if index < len(pool):
                add(pool[index])
    for row in global_results:
        add(row)

    return {
        "ids": [[r["id"] for r in selected]],
        "documents": [[r["document"] for r in selected]],
        "metadatas": [[r["metadata"] for r in selected]],
        "distances": [[r["distance"] for r in selected]],
    }


# ===== MIZAN CALENDAR RETRIEVAL V2 =====
# Vocabulaire de recherche multilingue, sans page, passage, ni taux predefini.
# Les termes permettent de cibler le sujet, pas de produire des reponses.
SOLAR = re.compile(
    r"\b(?:solar|gregorian|solaire|gregorien(?:ne)?s?|bissextile?s?|leap year)\b"
    r"|شمس(?:ي|ية)|ميلادي(?:ة)?|كبيسة"
)
LUNAR = re.compile(
    r"\b(?:lunar|lunaire?s?|hijri|hegirien(?:ne)?s?|hijra)\b"
    r"|قمر(?:ي|ية)|هجري(?:ة)?"
)
RATE = re.compile(
    r"\b(?:rate|rates|percent(?:age)?|taux|pourcentage)\b|[%٪]|نسبة|معدل"
)


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def calendar_profile(question):
    q = normalize(question)
    solar, lunar = bool(SOLAR.search(q)), bool(LUNAR.search(q))
    if not (solar or lunar):
        return None
    return solar, lunar, bool(RATE.search(q))


def lexical_evidence(text, profile):
    """Priorite lexicale: le passage parle effectivement du calendrier demande."""
    solar_q, lunar_q, rate_q = profile
    value = normalize(text)
    solar = bool(SOLAR.search(value))
    lunar = bool(LUNAR.search(value))
    rate = bool(RATE.search(value))
    # Si l'annee solaire est demandee, une simple mention de l'annee
    # lunaire ne suffit pas a etablir une regle solaire.
    calendar = solar if solar_q else lunar
    return int(calendar), int(calendar and rate_q and rate), int(calendar and solar and lunar)


def calendar_query(question, groups, n, profile):
    solar, lunar, rate = profile
    if solar:
        topic = "Zakah solar year Gregorian calendar lunar year Hijri calendar"
    else:
        topic = "Zakah lunar year Hijri calendar duration lunar year Hawl"
    if rate:
        topic += " Zakah rate percentage adjustment annual calculation"
    else:
        topic += " conditions duration annual calculation Hawl"
    # Encodage groupe, sans appel LLM. Le score de similarite retourne
    # reste celui de la vraie question, pas celui du focus reformule.
    vectors = np.asarray(model.encode(
        ["query: " + question, "query: " + topic],
        normalize_embeddings=True
    ), dtype=np.float32)

    files = list(dict.fromkeys(f for _, names in groups for f in names))
    # 2545 passages au total: lecture exacte des seuls ouvrages demandes.
    # Aucun ajout, suppression ou recalcul d'embedding dans ChromaDB.
    data = collection.get(
        where={"source": {"$in": files}},
        include=["documents", "metadatas", "embeddings"],
    )
    if not data["ids"]:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    matrix = np.asarray(data["embeddings"], dtype=np.float32)
    if matrix.ndim != 2 or matrix.shape[1] != vectors.shape[1]:
        raise ValueError("Dimensions des embeddings incoherentes dans ChromaDB.")
    matrix = matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)
    scores = matrix @ vectors.T
    preference = "_ar.pdf" if re.search(r"[\u0600-\u06ff]", question) else "_en.pdf"
    ranked = []
    for i, (ident, doc, meta) in enumerate(zip(data["ids"], data["documents"], data["metadatas"])):
        evidence = lexical_evidence(doc, profile)
        full, focus = map(float, scores[i])
        ranked.append({
            "id": ident, "document": doc, "metadata": meta,
            "distance": float(1 - np.clip(full, -1, 1)),
            "full": full, "focus": focus, "evidence": evidence,
            "preferred_language": meta["source"].endswith(preference),
        })

    def priority(row):
        direct, rate_match, both = row["evidence"]
        # La correspondance explicite au theme prime sur la similarite
        # d'une longue question comparative. La langue n'est qu'un bonus.
        return (direct, rate_match,
                .65 * row["focus"] + .35 * row["full"]
                + .015 * both + .012 * row["preferred_language"])

    pools = []
    for _, names in groups:
        pool = sorted((r for r in ranked if r["metadata"]["source"] in names),
                      key=priority, reverse=True)
        direct = [r for r in pool if r["evidence"][0]]
        if direct:
            # Les passages hors sujet ne noient plus les preuves directes.
            # Garder aussi le meilleur resultat lexicalement pertinent de la
            # question originale, puis les autres par pertinence reformulee.
            best_full = max(direct, key=lambda r: (
                r["evidence"][1], r["full"]))
            pool = [direct[0]]
            if best_full["id"] != pool[0]["id"]:
                pool.append(best_full)
            used = {r["id"] for r in pool}
            pool.extend(r for r in direct if r["id"] not in used)
        else:
            # Si le lexique OCR ne reconnait pas de terme, conserver une
            # recherche semantique, sans inventer de preuve.
            pool = pool[:2]
        pools.append(pool[:6])

    # Intercaler les ouvrages: pas de remplissage par des sources tierces.
    selected, seen = [], set()
    for index in range(max(map(len, pools), default=0)):
        for pool in pools:
            if index < len(pool) and len(selected) < n:
                row = pool[index]
                if row["id"] not in seen:
                    selected.append(row)
                    seen.add(row["id"])
    return {
        "ids": [[r["id"] for r in selected]],
        "documents": [[r["document"] for r in selected]],
        "metadatas": [[r["metadata"] for r in selected]],
        "distances": [[r["distance"] for r in selected]],
    }


def retrieve(question, top_k=15):
    """Recherche par theme pour les questions calendaires avec ouvrage nomme.

    Les autres questions conservent exactement leur chemin de recherche V1.
    """
    question = question.strip()
    if not question:
        raise ValueError("La question est vide.")
    groups = requested_sources(question)
    profile = calendar_profile(question)
    if not groups or profile is None:
        return _legacy_retrieve(question, top_k=top_k)
    n = min(max(1, int(top_k)), collection.count())
    if not n:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
    return calendar_query(question, groups, n, profile)
