"""Интерфейс OCR, PaddleOCR и заглушка для локального запуска."""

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


class PaddleOCREngine:
    """Адаптер PaddleOCR 3.x с совместимостью с API 2.x.

    Импорт модели выполняется лениво, поэтому сервер с ``NOTES_OCR_ENGINE=stub``
    не требует установки тяжёлых OCR-зависимостей.
    """

    name = "paddleocr"

    def __init__(self) -> None:
        import os

        os.environ.setdefault("FLAGS_use_mkldnn", "0")
        try:
            import paddleocr
        except ImportError as exc:
            raise RuntimeError(
                "Для NOTES_OCR_ENGINE=paddleocr установите зависимости "
                "из requirements-ocr.txt"
            ) from exc

        version = getattr(paddleocr, "__version__", "3")
        self._v3 = str(version).split(".", 1)[0].isdigit() and int(str(version).split(".", 1)[0]) >= 3
        if self._v3:
            options = {
                "lang": "ru",
                "use_doc_orientation_classify": False,
                "use_doc_unwarping": False,
                "use_textline_orientation": False,
                "text_det_limit_type": "max",
                "text_det_limit_side_len": 960,
            }
            try:
                self._ocr = paddleocr.PaddleOCR(enable_mkldnn=False, **options)
            except (TypeError, ValueError):
                options.pop("text_det_limit_type")
                options.pop("text_det_limit_side_len")
                self._ocr = paddleocr.PaddleOCR(**options)
        else:
            self._ocr = paddleocr.PaddleOCR(lang="ru", use_angle_cls=False, show_log=False)

    def recognize(self, image: bytes) -> OCRResult:
        import cv2
        import numpy as np

        decoded = cv2.imdecode(np.frombuffer(image, dtype=np.uint8), cv2.IMREAD_COLOR)
        if decoded is None:
            raise ValueError("Не удалось декодировать изображение")

        texts: list[str] = []
        scores: list[float] = []
        if self._v3:
            for result in self._ocr.predict(decoded):
                texts.extend(str(t) for t in result.get("rec_texts", []))
                scores.extend(float(s) for s in result.get("rec_scores", []))
        else:
            for page in self._ocr.ocr(decoded, cls=False) or []:
                for _box, pair in page or []:
                    if pair:
                        texts.append(str(pair[0]))
                        if len(pair) > 1:
                            scores.append(float(pair[1]))
        confidence = sum(scores) / len(scores) if scores else None
        return OCRResult(text="\n".join(texts), engine=self.name, confidence=confidence)


_ENGINES: dict[str, type] = {"stub": StubOCREngine, "paddleocr": PaddleOCREngine}


def get_ocr_engine(name: str) -> OCREngine:
    try:
        return _ENGINES[name]()
    except KeyError:
        raise ValueError(f"Неизвестный движок OCR: {name!r}. Доступны: {sorted(_ENGINES)}") from None
