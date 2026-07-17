from __future__ import annotations

from typing import Any

from config import DOCUMENT_KEYWORDS
from extractor import extract_vin_global
from text_utils import normalize_text


def identify_document(text: str, lines: list[dict[str, Any]]) -> dict[str, Any]:
    normalized = normalize_text(text)
    matched_keywords = [
        keyword for keyword in DOCUMENT_KEYWORDS
        if normalize_text(keyword) in normalized
    ]

    vin = extract_vin_global(text)

    keyword_score = min(0.8, len(matched_keywords) * 0.1)
    vin_score = 0.2 if vin else 0.0
    confidence = round(min(1.0, keyword_score + vin_score), 2)

    # Dokument môže byť technický preukaz aj pri chybne rozpoznanom VIN.
    is_technical_document = (
        len(matched_keywords) >= 4
        or (len(matched_keywords) >= 2 and vin is not None)
    )

    return {
        "is_technical_document": is_technical_document,
        "document_type": (
            "VEHICLE_TECHNICAL_CERTIFICATE"
            if is_technical_document else "UNKNOWN"
        ),
        "confidence": confidence,
        "matched_keywords": matched_keywords,
    }
