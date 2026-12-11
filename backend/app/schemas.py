"""Схемы ответов API.

Контракт shared/api_spec.md v0.1 фиксирует эндпоинты и формат ответа чата
({answer, sources[], answerable}). Поля остальных ответов в контракте не описаны:
здесь они предложены бэкендом и требуют согласования с потоком mobile (см. README).
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class NoteStatus(str, Enum):
    processing = "processing"
    ready = "ready"
    failed = "failed"


class PageResult(BaseModel):
    index: int = Field(description="Номер страницы в загрузке, с 0")
    text: str = Field(description="Распознанный текст страницы")
    ocr_engine: str = Field(description="Какой движок OCR дал текст")
    confidence: float | None = Field(default=None, description="Уверенность движка 0..1, если есть")


class NoteCreated(BaseModel):
    note_id: str
    status: NoteStatus
    pages: int


class NoteSummary(BaseModel):
    """Элемент списка GET /notes."""

    note_id: str
    status: NoteStatus
    subject: str | None = None
    topic: str | None = None
    created_at: datetime
    pages: int


class NoteDetail(BaseModel):
    """Ответ GET /notes/{id}: распознанный текст, предмет, тема, краткая выжимка."""

    note_id: str
    status: NoteStatus
    created_at: datetime
    text: str = Field(description="Текст всех страниц через пустую строку")
    pages: list[PageResult]
    subject: str | None = Field(default=None, description="Предмет; null, пока классификатор не подключён")
    topic: str | None = Field(default=None, description="Тема; null, пока классификатор не подключён")
    summary: str | None = Field(default=None, description="Краткая выжимка; null, пока модуль не подключён")


class NoteList(BaseModel):
    items: list[NoteSummary]
    total: int


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ChatSource(BaseModel):
    page: int = Field(description="Номер страницы, с 0")
    fragment: str = Field(description="Фрагмент текста лекции, на который опирается ответ")


class ChatResponse(BaseModel):
    """Формат зафиксирован в контракте: {answer, sources[], answerable}."""

    answer: str
    sources: list[ChatSource]
    answerable: bool
