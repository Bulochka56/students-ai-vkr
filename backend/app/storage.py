"""Хранилище конспектов.

Фото пишутся на диск в storage_dir/{note_id}/, метаданные пока держатся в памяти
(при перезапуске сервера список конспектов теряется). Позже заменить на SQLite/PostgreSQL.
"""

import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from app.schemas import NoteStatus, PageResult


@dataclass
class Note:
    note_id: str
    created_at: datetime
    status: NoteStatus = NoteStatus.processing
    pages: list[PageResult] = field(default_factory=list)
    subject: str | None = None
    topic: str | None = None
    summary: str | None = None

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)


class NoteStore:
    def __init__(self, root: Path):
        self.root = root
        self._notes: dict[str, Note] = {}
        self._lock = Lock()

    def create(self, images: list[tuple[str, bytes]]) -> Note:
        """images: список (расширение файла, байты). Сохраняет фото и регистрирует конспект."""
        note = Note(note_id=uuid.uuid4().hex, created_at=datetime.now(timezone.utc))
        folder = self.root / note.note_id
        folder.mkdir(parents=True, exist_ok=False)
        for i, (ext, data) in enumerate(images):
            (folder / f"page_{i:03d}{ext}").write_bytes(data)
        with self._lock:
            self._notes[note.note_id] = note
        return note

    def get(self, note_id: str) -> Note | None:
        with self._lock:
            return self._notes.get(note_id)

    def list(self) -> list[Note]:
        with self._lock:
            return sorted(self._notes.values(), key=lambda n: n.created_at, reverse=True)

    def delete(self, note_id: str) -> bool:
        with self._lock:
            note = self._notes.pop(note_id, None)
        if note is None:
            return False
        shutil.rmtree(self.root / note_id, ignore_errors=True)
        return True
