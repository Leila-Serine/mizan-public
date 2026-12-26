
import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from rag import generate_answer
from retriever import collection


# 1. Configuration de l'application
app = FastAPI(
    title="Zakat Chatbot API",
    description="API documentaire multilingue specialisee dans la Zakat",
    version="1.0.0"
)

logger = logging.getLogger(__name__)


# 2. Autoriser les requetes du frontend Next.js
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)


# 3. Modeles de donnees
class ChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=2000
    )


class Source(BaseModel):
    id: str
    passage_id: str
    source: str
    page: int
    similarity: float
    excerpt: str


class ChatResponse(BaseModel):
    question: str
    answer: str
    sources: list[Source]
    model: str


# 4. Route principale
@app.get("/")
def home():
    return {
        "name": "Zakat Chatbot API",
        "version": "1.0.0",
        "status": "running"
    }


# 5. Verification de l'etat du backend
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "collection": collection.name,
        "indexed_passages": collection.count()
    }


# 6. Route de conversation
@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="La question ne peut pas etre vide."
        )

    try:
        result = generate_answer(question)
        return ChatResponse(**result)

    except Exception:
        logger.exception("Erreur pendant la generation RAG")

        raise HTTPException(
            status_code=502,
            detail="Impossible de generer une reponse. Reessayez."
        )

# === MIZAN DOCUMENT ROUTES ===
from document_routes import router as mizan_documents_router
app.include_router(mizan_documents_router)
# === END MIZAN DOCUMENT ROUTES ===
