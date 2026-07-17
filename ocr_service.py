from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import fitz
from paddleocr import PaddleOCR

from config import MIN_OCR_CONFIDENCE, TEMP_DIRECTORY

_ocr_instance: PaddleOCR | None = None


def get_ocr() -> PaddleOCR:
    global _ocr_instance
    if _ocr_instance is None:
        _ocr_instance = PaddleOCR(
            lang="en",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
    return _ocr_instance


def convert_pdf_to_images(pdf_path: Path) -> list[Path]:
    TEMP_DIRECTORY.mkdir(parents=True, exist_ok=True)
    image_paths: list[Path] = []

    with fitz.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            pixmap = page.get_pixmap(dpi=300, alpha=False)
            image_path = TEMP_DIRECTORY / f"{pdf_path.stem}_page_{page_number}.png"
            pixmap.save(str(image_path))
            image_paths.append(image_path)

    return image_paths


def get_ocr_images(input_path: Path) -> list[Path]:
    if input_path.suffix.lower() == ".pdf":
        return convert_pdf_to_images(input_path)
    return [input_path]


def extract_result_data(result: Any) -> dict[str, Any]:
    data = result.json
    if isinstance(data, dict) and isinstance(data.get("res"), dict):
        return data["res"]
    return data if isinstance(data, dict) else {}


def run_ocr(
    input_path: Path,
    print_raw_json: bool = False,
) -> tuple[str, list[dict[str, Any]]]:
    all_lines: list[dict[str, Any]] = []
    ocr = get_ocr()

    for image_path in get_ocr_images(input_path):
        results = ocr.predict(str(image_path))

        for result in results:
            if print_raw_json:
                print(json.dumps(result.json, ensure_ascii=False, indent=2, default=str))

            data = extract_result_data(result)
            texts = data.get("rec_texts", [])
            scores = data.get("rec_scores", [])

            for index, text in enumerate(texts):
                text = str(text).strip()
                if not text:
                    continue

                confidence = None
                if index < len(scores):
                    try:
                        confidence = float(scores[index])
                    except (TypeError, ValueError):
                        pass

                all_lines.append({"text": text, "confidence": confidence})

    accepted_lines = [
        line for line in all_lines
        if line["confidence"] is None or line["confidence"] >= MIN_OCR_CONFIDENCE
    ]

    full_text = "\n".join(line["text"] for line in accepted_lines)
    return full_text, accepted_lines
