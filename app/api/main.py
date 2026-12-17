"""Application FastAPI de Platícame. Les routes métier arrivent en T02.

Lancement : uvicorn app.api.main:app --reload
"""

from fastapi import FastAPI

app = FastAPI(title="Platícame", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    """Indique que le backend répond."""
    return {"status": "ok"}
