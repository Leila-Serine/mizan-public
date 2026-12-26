
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

# Configuration
BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "chromadb"
MODEL_NAME = "intfloat/multilingual-e5-small"
COLLECTION_NAME = "zakat_v1"

# Charger le modele d'embedding
model = SentenceTransformer(
    MODEL_NAME,
    local_files_only=True,
    trust_remote_code=False
)

# Connexion a ChromaDB
client = chromadb.PersistentClient(
    path=str(DB_PATH)
)

collection = client.get_collection(
    name=COLLECTION_NAME,
    embedding_function=None
)


def retrieve(question, top_k=15):
    """Rechercher les passages les plus pertinents."""

    question = question.strip()

    if not question:
        raise ValueError("La question est vide.")

    query_embedding = model.encode(
        ["query: " + question],
        normalize_embeddings=True
    )

    results = collection.query(
        query_embeddings=query_embedding.tolist(),
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    return results


# Test du moteur de recherche
if __name__ == "__main__":

    print(f"Collection : {COLLECTION_NAME}")
    print(f"Passages disponibles : {collection.count()}")

    question = input("\nPosez votre question : ")

    results = retrieve(question)

    for i, document in enumerate(results["documents"][0]):

        metadata = results["metadatas"][0][i]
        distance = results["distances"][0][i]

        print(f"\n--- Resultat {i + 1} ---")
        print("ID :", results["ids"][0][i])
        print("Source :", metadata["source"])
        print("Page :", metadata["page"])
        print("Similarite :", round(1 - distance, 4))
        print("Texte :", document)
