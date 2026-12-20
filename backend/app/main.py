"""Точка входа: uvicorn app.main:app --reload"""

from fastapi import FastAPI

from app.config import Settings, get_settings
from app.routers import notes
from app.services.llm import get_llm_provider
from app.services.ocr import get_ocr_engine
from app.services.subject import SubjectClassifier
from app.storage import NoteStore


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="Ассистент по рукописным конспектам",
        version="0.2.0",
        description="Бэкенд ВКР. Контракт: shared/api_spec.md v0.2. Поддерживает OCR и определение предмета.",
    )
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    app.state.settings = settings
    app.state.store = NoteStore(settings.storage_dir)
    app.state.ocr = get_ocr_engine(settings.ocr_engine)
    app.state.subject_classifier = SubjectClassifier(settings.subject_model_path)
    app.state.llm = get_llm_provider(settings)
    app.include_router(notes.router)

    @app.get("/health", tags=["service"])
    def health() -> dict:
        return {"status": "ok", "ocr_engine": app.state.ocr.name, "llm_provider": app.state.llm.name}

    return app


app = create_app()

