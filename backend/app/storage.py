"""Метаданные конспектов в SQLite, фотографии в storage_dir/{note_id}/."""

import shutil
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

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
        self._uploads = root / ".pending-uploads"
        self._uploads.mkdir(parents=True, exist_ok=True)
        with self._transaction(write=True) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    note_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('processing', 'ready', 'failed')),
                    subject TEXT,
                    topic TEXT,
                    summary TEXT,
                    deleting INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS pages (
                    note_id TEXT NOT NULL REFERENCES notes(note_id) ON DELETE CASCADE,
                    page_index INTEGER NOT NULL,
                    filename TEXT NOT NULL,
                    text TEXT,
                    ocr_engine TEXT,
                    confidence REAL,
                    PRIMARY KEY (note_id, page_index)
                )
            """)
            self._recover_files(db)

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.root / "notes.sqlite3")) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                # Сериализуем операции с файлами между процессами через SQLite.
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db

    @staticmethod
    def _remove_folder(folder: Path) -> None:
        try:
            shutil.rmtree(folder)
        except FileNotFoundError:
            if folder.exists():
                raise

    def _publish_upload(self, note_id: str) -> None:
        stage = self._uploads / note_id
        if stage.exists():
            stage.rename(self.root / note_id)

    def _finish_delete(self, db: sqlite3.Connection, note_id: str) -> bool:
        deleted = db.execute("DELETE FROM notes WHERE note_id = ? AND deleting = 1", (note_id,))
        if not deleted.rowcount:
            return False
        self._remove_folder(self._uploads / note_id)
        self._remove_folder(self.root / note_id)
        return True

    def _recover_files(self, db: sqlite3.Connection) -> None:
        for row in db.execute("SELECT note_id FROM notes WHERE deleting = 1").fetchall():
            self._finish_delete(db, row["note_id"])
        for stage in self._uploads.iterdir():
            if not stage.is_dir() or len(stage.name) != 32 or any(c not in "0123456789abcdef" for c in stage.name):
                continue
            row = db.execute("SELECT 1 FROM notes WHERE note_id = ?", (stage.name,)).fetchone()
            if row is None:
                self._remove_folder(stage)
            else:
                self._publish_upload(stage.name)

    def create(self, images: list[tuple[str, bytes]]) -> Note:
        """images: список (расширение файла, байты). Сохраняет фото и регистрирует конспект."""
        note = Note(note_id=uuid.uuid4().hex, created_at=datetime.now(timezone.utc))
        stage = self._uploads / note.note_id
        with self._transaction(write=True) as db:
            folder = self.root / note.note_id
            if folder.exists() or folder.is_symlink():
                raise FileExistsError(folder)
            stage.mkdir()
            try:
                db.execute(
                    "INSERT INTO notes (note_id, created_at, status) VALUES (?, ?, ?)",
                    (note.note_id, note.created_at.isoformat(), note.status.value),
                )
                for index, (ext, data) in enumerate(images):
                    filename = f"page_{index:03d}{ext}"
                    (stage / filename).write_bytes(data)
                    db.execute(
                        "INSERT INTO pages (note_id, page_index, filename) VALUES (?, ?, ?)",
                        (note.note_id, index, filename),
                    )
            except (OSError, sqlite3.Error):
                self._remove_folder(stage)
                raise
        # До commit незавершённая загрузка удаляется из staging при восстановлении.
        # После commit staging содержит все страницы и может быть опубликован при запуске.
        with self._transaction(write=True):
            self._publish_upload(note.note_id)
        return note

    def save_result(self, note: Note) -> None:
        with self._transaction(write=True) as db:
            updated = db.execute(
                """
                UPDATE notes SET status = ?, subject = ?, topic = ?, summary = ?
                WHERE note_id = ? AND deleting = 0
                """,
                (note.status.value, note.subject, note.topic, note.summary, note.note_id),
            )
            if updated.rowcount:
                db.executemany(
                    """
                    UPDATE pages SET text = ?, ocr_engine = ?, confidence = ?
                    WHERE note_id = ? AND page_index = ?
                    """,
                    [(p.text, p.ocr_engine, p.confidence, note.note_id, p.index) for p in note.pages],
                )

    def _read_notes(self, note_id: str | None = None) -> list[Note]:
        with self._transaction() as db:
            rows = db.execute(
                """
                SELECT n.*, p.page_index, p.text, p.ocr_engine, p.confidence
                FROM notes n
                LEFT JOIN pages p ON p.note_id = n.note_id AND p.ocr_engine IS NOT NULL
                WHERE n.deleting = 0 AND (? IS NULL OR n.note_id = ?)
                ORDER BY n.created_at DESC, n.note_id, p.page_index
                """,
                (note_id, note_id),
            ).fetchall()
        notes: dict[str, Note] = {}
        for row in rows:
            key = row["note_id"]
            if key not in notes:
                notes[key] = Note(
                    note_id=key,
                    created_at=datetime.fromisoformat(row["created_at"]),
                    status=NoteStatus(row["status"]),
                    subject=row["subject"],
                    topic=row["topic"],
                    summary=row["summary"],
                )
            if row["page_index"] is not None:
                notes[key].pages.append(PageResult(
                    index=row["page_index"],
                    text=row["text"],
                    ocr_engine=row["ocr_engine"],
                    confidence=row["confidence"],
                ))
        return list(notes.values())

    def get(self, note_id: str) -> Note | None:
        return next(iter(self._read_notes(note_id)), None)

    def list(self) -> list[Note]:
        return self._read_notes()

    def delete(self, note_id: str) -> bool:
        with self._transaction(write=True) as db:
            updated = db.execute("UPDATE notes SET deleting = 1 WHERE note_id = ?", (note_id,))
            if not updated.rowcount:
                return False
        # Сначала фиксируем намерение, чтобы даже частично удалённые фото можно было дочистить.
        with self._transaction(write=True) as db:
            return self._finish_delete(db, note_id)
