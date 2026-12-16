
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database.session import Base, engine

# Import models before create_all
from app.models import Document, DocumentChunk

from app.api.routes.documents import router as document_router
from app.api.routes.extraction import router as extraction_router
from app.api.routes.invoices import router as invoice_router
from app.api.routes.search import router as search_router

from app.api.routes.session import router as session_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "AI-powered document extraction, "
        "validation and search platform."
    ),
    version="1.0.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.ALLOWED_ORIGINS.split(",")
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(document_router)
app.include_router(extraction_router)
app.include_router(invoice_router)
app.include_router(search_router)
app.include_router(session_router)


@app.get("/")
def root():
    return {
        "message": "AI Document Intelligence API",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }
