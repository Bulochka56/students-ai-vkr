"""Варианты предобработки. Вход и выход: numpy RGB uint8 (H, W, 3)."""
from __future__ import annotations

import cv2
import numpy as np


def _gray(img):
    return cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)


def _rgb(g):
    return cv2.cvtColor(g, cv2.COLOR_GRAY2RGB)


def none(img):
    return img


def gray(img):
    return _rgb(_gray(img))


def clahe(img):
    """Выравнивание контраста (CLAHE)."""
    return _rgb(cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(_gray(img)))


def otsu(img):
    g = cv2.GaussianBlur(_gray(img), (3, 3), 0)
    return _rgb(cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1])


def adaptive(img):
    """Локальная бинаризация: устойчива к теням."""
    g = _gray(img)
    k = max(15, (min(g.shape) // 20) | 1)
    return _rgb(cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, k, 15))


def deskew(img):
    """Выравнивание наклона по минимальному прямоугольнику чернил (углы до ±15°)."""
    g = _gray(img)
    bw = cv2.threshold(cv2.GaussianBlur(g, (3, 3), 0), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    pts = cv2.findNonZero(bw)
    if pts is None or len(pts) < 50:
        return img
    angle = cv2.minAreaRect(pts)[-1]
    angle = angle - 90 if angle > 45 else angle
    if abs(angle) < 0.3 or abs(angle) > 15:
        return img
    h, w = g.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


PREPROCESSORS = {"none": none, "gray": gray, "clahe": clahe, "otsu": otsu, "adaptive": adaptive, "deskew": deskew}
