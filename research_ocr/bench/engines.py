"""Обёртки OCR-движков с единым интерфейсом.

engine.recognize(img_rgb, mode) -> str
  mode="line": картинка — одна строка/слово; mode="page": целая страница (несколько строк).
Тяжёлые зависимости импортируются только при создании движка.
"""
from __future__ import annotations

import os
import shutil

import cv2
import numpy as np


def group_into_lines(items: list[tuple[float, float, float, float, str]]) -> str:
    """items: (x0, y0, x1, y1, text) -> текст по строкам (сверху вниз, слева направо)."""
    if not items:
        return ""
    items = sorted(items, key=lambda b: (b[1] + b[3]) / 2)
    lines, cur, cur_y, cur_h = [], [items[0]], (items[0][1] + items[0][3]) / 2, items[0][3] - items[0][1]
    for it in items[1:]:
        cy, h = (it[1] + it[3]) / 2, it[3] - it[1]
        if abs(cy - cur_y) <= 0.6 * max(h, cur_h):
            cur.append(it)
        else:
            lines.append(cur)
            cur, cur_y, cur_h = [it], cy, h
        cur_y = sum((b[1] + b[3]) / 2 for b in cur) / len(cur)
        cur_h = max(b[3] - b[1] for b in cur)
    lines.append(cur)
    return "\n".join(" ".join(b[4] for b in sorted(ln, key=lambda b: b[0])) for ln in lines)


def segment_lines(img: np.ndarray, min_h: int = 25) -> list[np.ndarray]:
    """Простая сегментация страницы на строки по горизонтальной проекции (для TrOCR на страницах).

    Грубый метод: плохо работает с наклоном и сильными тенями; ограничение учитывается в выводах."""
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    bw = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 51, 15)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    prof = cv2.GaussianBlur(bw.sum(axis=1).astype(np.float32).reshape(-1, 1), (1, 0), sigmaX=0, sigmaY=max(3, img.shape[0] // 150)).ravel()
    thr = prof.max() * 0.08
    rows, start = [], None
    for y, v in enumerate(prof):
        if v > thr and start is None:
            start = y
        elif v <= thr and start is not None:
            if y - start >= min_h:
                rows.append((start, y))
            start = None
    if start is not None and len(prof) - start >= min_h:
        rows.append((start, len(prof)))
    return [img[max(a - 5, 0):b + 5] for a, b in rows] or [img]


class Engine:
    name = "base"

    def __init__(self, **_):
        pass

    def info(self) -> str:
        return ""

    def recognize(self, img: np.ndarray, mode: str) -> str:
        raise NotImplementedError


class Oracle(Engine):
    """Служебный: пустой ответ. Даёт CER=1.0, проверяет конвейер без моделей."""
    name = "empty"

    def recognize(self, img, mode):
        return ""


class Tesseract(Engine):
    name = "tesseract"

    def __init__(self, device="cpu", cmd=None, lang="rus", **_):
        import pytesseract
        cmd = cmd or os.environ.get("TESSERACT_CMD")
        if not cmd:
            for c in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                      r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
                if os.path.exists(c):
                    cmd = c
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        elif not shutil.which("tesseract"):
            raise RuntimeError("Tesseract не найден: установите (UB-Mannheim) и укажите --tesseract-cmd или TESSERACT_CMD")
        self.pt, self.lang = pytesseract, lang
        langs = self.pt.get_languages()
        if lang not in langs:
            raise RuntimeError(f"В Tesseract нет языка '{lang}' (есть: {langs}). Поставьте rus.traineddata")
        self.ver = str(self.pt.get_tesseract_version())

    def info(self):
        return f"tesseract {self.ver}, lang={self.lang}, psm 7 (строка) / 4 (страница)"

    def recognize(self, img, mode):
        psm = 7 if mode == "line" else 4
        return self.pt.image_to_string(img, lang=self.lang, config=f"--psm {psm}").strip()


class EasyOCR(Engine):
    name = "easyocr"

    def __init__(self, device="auto", **_):
        import easyocr
        import torch
        gpu = torch.cuda.is_available() if device == "auto" else device == "cuda"
        self.r = easyocr.Reader(["ru", "en"], gpu=gpu)
        self.gpu, self.ver = gpu, getattr(easyocr, "__version__", "?")

    def info(self):
        return f"easyocr {self.ver}, ru+en, gpu={self.gpu}, readtext (строка: без детектора, recognize)"

    def recognize(self, img, mode):
        if mode == "line":
            res = self.r.recognize(img, horizontal_list=[[0, img.shape[1], 0, img.shape[0]]], free_list=[])
            return " ".join(t for _, t, _ in res)
        items = []
        for box, text, _ in self.r.readtext(img):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            items.append((min(xs), min(ys), max(xs), max(ys), text))
        return group_into_lines(items)


class PaddleOCREngine(Engine):
    name = "paddleocr"

    def __init__(self, device="auto", **_):
        os.environ.setdefault("FLAGS_use_mkldnn", "0")
        import paddleocr
        self.ver = getattr(paddleocr, "__version__", "?")
        self.v3 = int(self.ver.split(".")[0]) >= 3 if self.ver[0].isdigit() else True
        if self.v3:
            # enable_mkldnn=False: обход ошибки oneDNN/PIR в PaddlePaddle 3.x на Windows
            # (NotImplementedError ConvertPirAttribute2RuntimeAttribute)
            kw = dict(lang="ru", use_doc_orientation_classify=False,
                      use_doc_unwarping=False, use_textline_orientation=False)
            kw.update(text_det_limit_type="max", text_det_limit_side_len=960)  # ограничение стороны для детектора
            try:
                self.ocr = paddleocr.PaddleOCR(enable_mkldnn=False, **kw)
            except (TypeError, ValueError):
                kw.pop("text_det_limit_type"); kw.pop("text_det_limit_side_len")
                self.ocr = paddleocr.PaddleOCR(**kw)
        else:
            self.ocr = paddleocr.PaddleOCR(lang="ru", use_angle_cls=False, show_log=False)

    def info(self):
        return f"paddleocr {self.ver}, lang=ru (PP-OCR, детектор+распознаватель; на строках тоже запускается детектор)"

    def recognize(self, img, mode):
        bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        scale = 1.0
        side = int(os.environ.get("PADDLE_MAX_SIDE", "1280"))
        if mode == "page" and max(bgr.shape[:2]) > side:  # снимки 4000x3000 забивают ОЗУ и считаются часами
            scale = side / max(bgr.shape[:2])
            bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        items = []
        if self.v3:
            for res in self.ocr.predict(bgr):
                for poly, text in zip(res["rec_polys"], res["rec_texts"]):
                    p = np.asarray(poly)
                    items.append((p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max(), text))
        else:
            for page in self.ocr.ocr(bgr, cls=False) or []:
                for poly, (text, _) in (page or []):
                    p = np.asarray(poly)
                    items.append((p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max(), text))
        return group_into_lines(items).replace("\n", " ") if mode == "line" else group_into_lines(items)


class TrOCR(Engine):
    """TrOCR распознаёт одну строку. Для страниц строки находятся проекцией (segment_lines)."""
    name = "trocr"
    MODEL = "kazars24/trocr-base-handwritten-ru"

    def __init__(self, device="auto", model=None, **_):
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        self.torch = torch
        self.dev = "cuda" if (device in ("auto", "cuda") and torch.cuda.is_available()) else "cpu"
        self.model_name = model or self.MODEL
        self.proc = TrOCRProcessor.from_pretrained(self.model_name)
        self.model = VisionEncoderDecoderModel.from_pretrained(self.model_name).to(self.dev).eval()
        if self.dev == "cuda":
            self.model.half()

    def info(self):
        return f"trocr {self.model_name}, device={self.dev}, beam=4; страницы: сегментация проекцией"

    def _line(self, imgs: list[np.ndarray]) -> list[str]:
        px = self.proc(images=imgs, return_tensors="pt").pixel_values.to(self.dev)
        if self.dev == "cuda":
            px = px.half()
        with self.torch.no_grad():
            ids = self.model.generate(px, num_beams=4, max_length=128)
        return [t.strip() for t in self.proc.batch_decode(ids, skip_special_tokens=True)]

    def recognize(self, img, mode):
        if mode == "line":
            return self._line([img])[0]
        lines = segment_lines(img)
        out = []
        for i in range(0, len(lines), 8):
            out += self._line(lines[i:i + 8])
        return "\n".join(out)


class TrOCRDet(TrOCR):
    """TrOCR + детектор слов CRAFT из EasyOCR (вместо проекции). Слова режутся и распознаются TrOCR,
    затем собираются в строки по координатам. Длинные строки (aspect > 5) режутся так же."""
    name = "trocr_det"

    def __init__(self, device="auto", model=None, **kw):
        super().__init__(device=device, model=model, **kw)
        import easyocr
        self.det = easyocr.Reader(["ru"], gpu=(self.dev == "cuda"), recognizer=False)

    def info(self):
        return super().info().replace("страницы: сегментация проекцией", "CRAFT (easyocr) -> слова -> TrOCR -> строки; aspect>5 режется")

    def recognize(self, img, mode):
        h, w = img.shape[:2]
        if mode == "line" and w / max(h, 1) <= 5:
            return self._line([img])[0]
        boxes = self.det.detect(img)[0][0]  # [x_min, x_max, y_min, y_max]
        if not boxes:
            return self._line([img])[0] if mode == "line" else ""
        pad = 4
        crops, items = [], []
        for x0, x1, y0, y1 in boxes:
            x0, x1, y0, y1 = max(int(x0) - pad, 0), min(int(x1) + pad, w), max(int(y0) - pad, 0), min(int(y1) + pad, h)
            if x1 - x0 < 8 or y1 - y0 < 8:
                continue
            crops.append(img[y0:y1, x0:x1])
            items.append((x0, y0, x1, y1))
        texts = []
        for i in range(0, len(crops), 16):
            texts += self._line(crops[i:i + 16])
        res = group_into_lines([(*b, t) for b, t in zip(items, texts) if t])
        return res.replace("\n", " ") if mode == "line" else res


ENGINES = {"empty": Oracle, "tesseract": Tesseract, "easyocr": EasyOCR,
           "paddleocr": PaddleOCREngine, "trocr": TrOCR, "trocr_det": TrOCRDet}
