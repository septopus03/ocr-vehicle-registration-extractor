from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from config import OUTPUT_DIRECTORY, SUPPORTED_FORMATS
from database import initialize_database, save_to_database
from document_identifier import identify_document
from extractor import extract_vehicle_data
from ocr_service import run_ocr
from validation import create_review_status


def process_document(
    input_file: str,
    print_raw_json: bool = False,
) -> dict[str, Any]:
    input_path = Path(input_file).expanduser().resolve()

    if not input_path.exists():
        raise FileNotFoundError(f"Súbor neexistuje: {input_path}")
    if input_path.suffix.lower() not in SUPPORTED_FORMATS:
        raise ValueError("Podporované formáty sú PDF, JPG, JPEG a PNG.")

    raw_text, lines = run_ocr(input_path, print_raw_json=print_raw_json)
    document = identify_document(raw_text, lines)
    vehicle = extract_vehicle_data(raw_text, lines)
    manual_review = create_review_status(document, vehicle)

    result = {
        "document_id": str(uuid.uuid4()),
        "source_filename": input_path.name,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "document": document,
        "vehicle": vehicle,
        "manual_review": manual_review,
        "raw_ocr_text": raw_text,
        "ocr_lines": lines,
    }

    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    stem = input_path.stem

    (OUTPUT_DIRECTORY / f"{stem}_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=4),
        encoding="utf-8",
    )
    (OUTPUT_DIRECTORY / f"{stem}_ocr.txt").write_text(raw_text, encoding="utf-8")

    initialize_database()
    save_to_database(result)
    return result
