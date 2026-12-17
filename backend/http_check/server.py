from pathlib import Path
from app.config import Settings
from app.main import create_app
from app.services.ocr import OCRResult

class CorpusOCREngine:
    name = "test-corpus-cs_01"
    def __init__(self, text: str):
        self.text = text
    def recognize(self, image: bytes) -> OCRResult:
        return OCRResult(text=self.text, engine=self.name, confidence=1.0)

root = Path(__file__).resolve().parents[2]
corpus = (root / "research_nlp" / "corpus" / "cs_01.txt").read_text(encoding="utf-8")
settings = Settings(_env_file=None, storage_dir=root / "backend" / "http_check" / "storage", ocr_engine="stub", llm_provider="stub")
app = create_app(settings)
app.state.ocr = CorpusOCREngine(corpus)

