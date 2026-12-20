"""Эндпоинты /notes по контракту shared/api_spec.md v0.2."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status

from app.schemas import (
    ChatRequest,
    ChatResponse,
    NoteCreated,
    NoteDetail,
    NoteList,
    NoteStatus,
    NoteSummary,
    PageResult,
)
from app.services.llm import LLMError, LLMTimeout
from app.services.rag import answer_from_pages, generate_answer
from app.storage import Note, NoteStore

router = APIRouter(prefix="/notes", tags=["notes"])

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/heic": ".heic", "image/webp": ".webp"}


def get_store(request: Request) -> NoteStore:
    return request.app.state.store


def _require(store: NoteStore, note_id: str) -> Note:
    note = store.get(note_id)
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Конспект не найден")
    return note


def _detail(note: Note) -> NoteDetail:
    return NoteDetail(
        note_id=note.note_id,
        status=note.status,
        created_at=note.created_at,
        text=note.text,
        pages=note.pages,
        subject=note.subject,
        topic=note.topic,
        summary=note.summary,
    )


@router.post("", response_model=NoteCreated, status_code=status.HTTP_201_CREATED)
async def upload_note(
    request: Request,
    files: list[UploadFile] = File(description="Фото страниц конспекта, по порядку"),
    store: NoteStore = Depends(get_store),
) -> NoteCreated:
    settings = request.app.state.settings
    if len(files) > settings.max_pages:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Не больше {settings.max_pages} страниц за раз")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    images: list[tuple[str, bytes]] = []
    for f in files:
        ext = ALLOWED_TYPES.get(f.content_type or "")
        if ext is None:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                f"Файл {f.filename!r}: тип {f.content_type!r} не поддерживается, нужны {sorted(ALLOWED_TYPES)}",
            )
        data = await f.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Файл {f.filename!r} больше {settings.max_upload_mb} МБ")
        if not data:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Файл {f.filename!r} пустой")
        images.append((ext, data))

    note = store.create(images)

    # Пока OCR синхронный: заглушка мгновенная. С реальной моделью перенести в фоновую задачу
    # (статус processing -> ready), mobile опрашивает GET /notes/{id}.
    ocr = request.app.state.ocr
    try:
        for i, (_, data) in enumerate(images):
            r = ocr.recognize(data)
            note.pages.append(PageResult(index=i, text=r.text, ocr_engine=r.engine, confidence=r.confidence))
        note.subject = request.app.state.subject_classifier.predict(note.text)
        note.status = NoteStatus.ready
    except Exception:
        note.status = NoteStatus.failed
        raise
    finally:
        store.save_result(note)

    return NoteCreated(note_id=note.note_id, status=note.status, pages=len(images))


@router.get("", response_model=NoteList)
def list_notes(
    subject: str | None = Query(default=None, description="Фильтр по предмету"),
    topic: str | None = Query(default=None, description="Фильтр по теме"),
    q: str | None = Query(default=None, description="Поиск подстроки в тексте, без учёта регистра"),
    store: NoteStore = Depends(get_store),
) -> NoteList:
    notes = store.list()
    if subject is not None:
        notes = [n for n in notes if n.subject == subject]
    if topic is not None:
        notes = [n for n in notes if n.topic == topic]
    if q:
        needle = q.lower()
        notes = [n for n in notes if needle in n.text.lower()]
    items = [
        NoteSummary(
            note_id=n.note_id, status=n.status, subject=n.subject, topic=n.topic, created_at=n.created_at, pages=len(n.pages)
        )
        for n in notes
    ]
    return NoteList(items=items, total=len(items))


@router.get("/{note_id}", response_model=NoteDetail)
def get_note(note_id: str, store: NoteStore = Depends(get_store)) -> NoteDetail:
    return _detail(_require(store, note_id))


@router.post(
    "/{note_id}/chat",
    response_model=ChatResponse,
    responses={
        502: {"description": "Сервис генерации ответа недоступен или вернул некорректный ответ"},
        504: {"description": "Истекло время ожидания ответа модели"},
    },
)
def chat(
    note_id: str, body: ChatRequest, request: Request, store: NoteStore = Depends(get_store)
) -> ChatResponse:
    note = _require(store, note_id)
    hit = answer_from_pages(body.question, note.pages)
    if hit is not None:
        page, fragment = hit
        try:
            answer = generate_answer(request.app.state.llm, body.question, page, fragment)
        except LLMTimeout:
            raise HTTPException(
                status.HTTP_504_GATEWAY_TIMEOUT, "Истекло время ожидания ответа модели."
            ) from None
        except LLMError:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY, "Сервис генерации ответа недоступен или вернул некорректный ответ."
            ) from None
        if answer is not None:
            return ChatResponse(answer=answer, sources=[{"page": page, "fragment": fragment}], answerable=True)
    return ChatResponse(
        answer="В тексте выбранного конспекта ответа нет.",
        sources=[],
        answerable=False,
    )


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: str, store: NoteStore = Depends(get_store)) -> None:
    if not store.delete(note_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Конспект не найден")

