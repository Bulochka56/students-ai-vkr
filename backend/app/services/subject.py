"""Загрузка и применение обученного классификатора предметов."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class SubjectClassifier:
    def __init__(self, model_path: Path | None):
        self._artifact = None
        if model_path is None:
            return

        try:
            import joblib

            self._artifact = joblib.load(model_path)
        except Exception:
            logger.warning("Не удалось загрузить классификатор предметов из %s", model_path, exc_info=True)

    def predict(self, text: str) -> str | None:
        if self._artifact is None or not text.strip():
            return None

        try:
            code, = self._artifact["pipeline"].predict([text])
            return self._artifact["labels"][code]
        except Exception:
            logger.warning("Не удалось определить предмет конспекта", exc_info=True)
            return None
