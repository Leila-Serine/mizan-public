"""MIZAN CALENDAR DIAGNOSTIC - verification des temoins FR02, sans LLM."""
from source_aware import retrieve, lexical_evidence, calendar_profile

question = "Que dit le passage AAOIFI sur le taux solaire et que rapporte le document ZATCA sur cette question ? Distingue les deux sources et leurs éventuelles différences."
targets = {("aaoifi_ss35_en.pdf", 10), ("zatca_zakat_en.pdf", 291)}
result = retrieve(question, top_k=15)
found = set()
for index, (ident, doc, meta, distance) in enumerate(zip(
    result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
), start=1):
    key = (meta["source"], int(meta["page"]))
    if key in targets:
        found.add(key)
    direct, rate, both = lexical_evidence(doc, calendar_profile(question))
    print(f"{index:2d} | {ident} | similarite {1-distance:.4f} | calendrier={direct} | taux={rate}")
print()
for source, page in sorted(targets):
    print(f"{'PRESENT' if (source,page) in found else 'ABSENT'} : {source} p. {page}")
if found == targets:
    print("2/2 temoins retrouves. Redemarre FastAPI et lance le test FR02.")
else:
    print(f"{len(found)}/2 temoins retrouves; envoie ce diagnostic avant de relancer OpenRouter.")
