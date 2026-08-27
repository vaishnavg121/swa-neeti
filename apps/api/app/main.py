from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.legal_routes import router as legal_router

app = FastAPI(title="Swa Neeti API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(legal_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
