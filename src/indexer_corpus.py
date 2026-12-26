
import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer
from test_recherche import load_data, prepare, MODEL

# 1. Charger le corpus vérifié
rows, digest = load_data()
items, excluded = prepare(rows)

print(f"Textes à indexer : {len(items)}")

# 2. Charger le modèle d'embedding
model = SentenceTransformer(
    MODEL,
    local_files_only=True,
    trust_remote_code=False
)

# 3. Préparer les textes
texts = [item["text"] for item in items]
inputs = ["passage: " + text for text in texts]

# 4. Générer les embeddings
embeddings = model.encode(
    inputs,
    batch_size=8,
    normalize_embeddings=True,
    show_progress_bar=True
)

# 5. Initialiser ChromaDB
db_path = Path(__file__).resolve().parents[1] / "data" / "chromadb"

client = chromadb.PersistentClient(path=str(db_path))

collection = client.get_or_create_collection(
    name="zakat_v1",
    metadata={
        "hnsw:space": "cosine",
        "model": MODEL,
        "corpus_sha256": digest
    }
)

if collection.metadata.get("corpus_sha256") != digest:
    raise ValueError("Le corpus de la collection a changé.")

# 6. Enregistrer les passages par lots
for start in range(0, len(items), 100):
    end = min(start + 100, len(items))

    collection.upsert(
        ids=[
            item["refs"][0]["id"]
            for item in items[start:end]
        ],
        documents=texts[start:end],
        embeddings=embeddings[start:end].tolist(),
        metadatas=[
            {
                "source": item["refs"][0]["source"],
                "page": item["refs"][0]["page"],
                "references": json.dumps(
                    item["refs"],
                    ensure_ascii=False
                )
            }
            for item in items[start:end]
        ]
    )

    print(f"Indexation : {end}/{len(items)}")

# 7. Vérification finale
assert collection.count() == len(items)

print("\nIndexation terminée.")
print(f"Passages enregistrés : {collection.count()}")
print(f"Base vectorielle : {db_path}")
