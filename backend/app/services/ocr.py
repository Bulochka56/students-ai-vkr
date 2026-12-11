"""Интерфейс OCR и заглушка.

Реальный движок (TrOCR / PaddleOCR / EasyOCR и т.д.) подключится после выбора
по итогам research_ocr: достаточно реализовать OCREngine и зарегистрировать его в get_ocr_engine.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class OCRResult:
    text: str
    engine: str
    confidence: float | None = None


class OCREngine(Protocol):
    name: str

    def recognize(self, image: bytes) -> OCRResult: ...


class StubOCREngine:
    """Ничего не распознаёт: возвращает фиксированный текст, чтобы mobile мог работать с API."""

    name = "stub"

    def recognize(self, image: bytes) -> OCRResult:
        text = (
            "[заглушка OCR] Здесь будет распознанный текст страницы. "
            f"Размер изображения: {len(image)} байт."
        )
        return OCRResult(text=text, engine=self.name, confidence=None)


_ENGINES: dict[str, type] = {"stub": StubOCREngine}


def get_ocr_engine(name: str) -> OCREngine:
    try:
        return _ENGINES[name]()
    except KeyError:
        raise ValueError(f"Неизвестный движок OCR: {name!r}. Доступны: {sorted(_ENGINES)}") from None
