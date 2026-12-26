"""Local PDF consultation for the seven indexed Mizān reference works."""
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter(prefix="/api/documents", tags=["documents"])

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
ALLOWED_PDFS = frozenset({
    "aaoifi_ss35_en.pdf",
    "aaoifi_ss35_ar.pdf",
    "alfaryan_zakat_ar.pdf",
    "alfuzai_zakat_ar.pdf",
    "kuwait_zakat_guide_ar.pdf",
    "zatca_zakat_en.pdf",
    "shihatah_zakat_en.pdf",
})


def find_document(filename: str) -> Path:
    # No user-supplied paths, directory listing, or other file types.
    if filename not in ALLOWED_PDFS:
        raise HTTPException(status_code=404, detail="Document non autorisé ou inconnu.")
    root = RAW_DIR.resolve()
    candidates = []
    if root.is_dir():
        direct = root / filename
        paths = [direct] if direct.is_file() else root.rglob(filename)
        for candidate in paths:
            try:
                resolved = candidate.resolve(strict=True)
                if resolved.is_relative_to(root) and resolved.is_file() and resolved.suffix.lower() == ".pdf":
                    candidates.append(resolved)
            except (OSError, RuntimeError):
                continue
    unique = list(dict.fromkeys(candidates))
    if not unique:
        raise HTTPException(status_code=404, detail=f"PDF introuvable dans data/raw : {filename}")
    if len(unique) != 1:
        raise HTTPException(status_code=409, detail=f"Plusieurs PDF portent ce nom dans data/raw : {filename}")
    return unique[0]


@router.get("/{filename}")
def open_document(filename: str):
    return FileResponse(
        path=find_document(filename),
        media_type="application/pdf",
        filename=filename,
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff"},
    )
