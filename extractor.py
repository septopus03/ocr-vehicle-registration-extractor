from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from config import CZECH_PLATE_PATTERN, DATE_PATTERN, VIN_PATTERN, YEAR_PATTERN
from text_utils import (
    compact_text,
    extract_after_labels,
    extract_near_labels,
    normalize_text,
)


def _vin_candidates_from_line(line: str) -> list[str]:
    compact = compact_text(line)
    candidates: list[str] = []

    # Most reliable case: VIN appears explicitly in the OCR line.
    vin_position = compact.find("VIN")
    if vin_position >= 0:
        tail = compact[vin_position + 3:]
        match = VIN_PATTERN.search(tail)
        if match:
            candidates.append(match.group(0))

    # Field E may appear as "3 E VIN..." or "E JKA...".
    field_e_match = re.search(r"(?:^|\d)E(?:VIN)?([A-HJ-NPR-Z0-9]{17})", compact)
    if field_e_match:
        candidates.append(field_e_match.group(1))

    # A clean standalone 17-character line can also be accepted.
    if VIN_PATTERN.fullmatch(compact):
        candidates.append(compact)

    return list(dict.fromkeys(candidates))


def extract_vin_contextual(lines: list[dict[str, Any]]) -> dict[str, Any]:
    for index, line_data in enumerate(lines):
        line_text = str(line_data["text"])
        normalized = normalize_text(line_text)
        compact = compact_text(line_text)

        context_hit = (
            "VIN" in normalized
            or "IDENTIFIKACNI CISLO VOZIDLA" in normalized
            or bool(re.search(r"(?:^|\d)E(?:VIN)?", compact))
        )
        if not context_hit:
            continue

        # Check the contextual line first, then only close neighbours.
        candidates = [line_data]
        candidates.extend(lines[index + 1:index + 3])
        candidates.extend(lines[max(0, index - 1):index])

        for candidate in candidates:
            found = _vin_candidates_from_line(str(candidate["text"]))
            if found:
                return {
                    "value": found[0],
                    "confidence": candidate.get("confidence"),
                    "source_text": candidate["text"],
                    "method": "contextual_vin",
                }

    return {
        "value": None,
        "confidence": None,
        "source_text": None,
        "method": "not_found",
    }


def extract_vin_global(text: str) -> str | None:
    """
    Conservative fallback. It intentionally avoids taking arbitrary
    17-character fragments from emissions/type-approval text.
    """
    for line in text.splitlines():
        found = _vin_candidates_from_line(line)
        if found:
            return found[0]
    return None


def validate_vin(vin: str | None) -> dict[str, Any]:
    if not vin:
        return {
            "valid": False,
            "length_valid": False,
            "characters_valid": False,
            "error": "VIN nebolo nájdené.",
        }

    vin = compact_text(vin)
    length_valid = len(vin) == 17
    characters_valid = bool(re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin))

    return {
        "valid": length_valid and characters_valid,
        "length_valid": length_valid,
        "characters_valid": characters_valid,
        "error": None if length_valid and characters_valid else "VIN nemá platný formát.",
    }


def extract_registration_plate(text: str, lines: list[dict[str, Any]]) -> dict[str, Any]:
    contextual = extract_near_labels(
        lines,
        [
            "REGISTRAČNÍ ZNAČKA",
            "REGISTRACNI ZNACKA",
            "REGISTRAČNÍ ČÍSLO",
            "REGISTRACNI CISLO",
            "SPZ",
            "RZ",
        ],
        before_lines=2,
        after_lines=4,
    )

    if contextual["value"]:
        compact_value = compact_text(contextual["value"])
        match = CZECH_PLATE_PATTERN.search(compact_value)
        if match:
            contextual["value"] = compact_text(match.group(0))
            return contextual

    normalized = normalize_text(text)
    match = CZECH_PLATE_PATTERN.search(normalized)
    if match:
        return {
            "value": compact_text(match.group(0)),
            "confidence": None,
            "method": "global_regex",
            "source_text": match.group(0),
        }

    return {"value": None, "confidence": None, "method": "not_found", "source_text": None}


def extract_date(text: str | None) -> tuple[str | None, int | None]:
    if not text:
        return None, None

    match = DATE_PATTERN.search(text)
    if match:
        day, month, year = match.groups()
        try:
            date_value = datetime(int(year), int(month), int(day))
            return date_value.strftime("%Y-%m-%d"), int(year)
        except ValueError:
            pass

    year_match = YEAR_PATTERN.search(text)
    if year_match:
        year = int(year_match.group(0))
        return None, year

    return None, None


def _brand_candidate(value: str) -> bool:
    normalized = normalize_text(value)
    if any(term in normalized for term in (
        "OBCHODNY NAZOV",
        "VYROBCA",
        "HEAVY IND",
        "MOTOR",
        "SCHVALENIA",
        "ROZMER",
    )):
        return False
    if len(value) > 30:
        return False
    return bool(re.search(r"[A-Za-zÀ-ž]", value))


def _model_candidate(value: str) -> bool:
    normalized = normalize_text(value)
    if any(term in normalized for term in (
        "ROZMER",
        "VYROBCA",
        "SCHVALENIA",
        "TYP / VARIANT",
    )):
        return False
    return 1 < len(value) <= 40


def _date_candidate(value: str) -> bool:
    return DATE_PATTERN.search(value) is not None or YEAR_PATTERN.search(value) is not None


def extract_vehicle_data(text: str, lines: list[dict[str, Any]]) -> dict[str, Any]:
    vin_contextual = extract_vin_contextual(lines)
    vin_global = extract_vin_global(text)

    # Contextual VIN is always preferred.
    selected_vin = vin_contextual["value"] or vin_global
    vin_validation = validate_vin(selected_vin)

    vin_double_check = bool(
        vin_global
        and vin_contextual["value"]
        and vin_global == vin_contextual["value"]
    )

    registration_plate = extract_registration_plate(text, lines)

    # On many large technical certificates the value D.1 is OCR-sorted
    # immediately before the label, therefore the preceding direction wins.
    brand = extract_near_labels(
        lines,
        ["TOVÁRNÍ ZNAČKA", "TOVARNI ZNACKA", "D.1 ZNAČKA", "D.1 ZNACKA", "D.1"],
        before_lines=3,
        after_lines=4,
        prefer_before=True,
        validator=_brand_candidate,
    )

    model = extract_near_labels(
        lines,
        [
            "OBCHODNÍ OZNAČENÍ",
            "OBCHODNI OZNACENI",
            "OBCHODNÝ NÁZOV",
            "OBCHODNY NAZOV",
            "D.3",
        ],
        before_lines=1,
        after_lines=4,
        prefer_before=False,
        validator=_model_candidate,
    )

    # Do not use a generic one-letter "B" label: it matched unrelated words.
    first_registration = extract_near_labels(
        lines,
        [
            "DATUM PRVNÍ REGISTRACE",
            "DATUM PRVNI REGISTRACE",
            "PRVNÍ REGISTRACE",
            "PRVNI REGISTRACE",
            "B DATUM",
        ],
        before_lines=2,
        after_lines=4,
        prefer_before=True,
        validator=_date_candidate,
    )

    registration_date, registration_year = extract_date(first_registration["value"])

    return {
        "vin": selected_vin,
        "registration_plate": registration_plate["value"],
        "brand": brand["value"],
        "model": model["value"],
        "first_registration_date": registration_date,
        "first_registration_year": registration_year,
        "validation": {
            "vin": vin_validation,
            "vin_global_value": vin_global,
            "vin_contextual_value": vin_contextual["value"],
            "vin_double_check_passed": vin_double_check,
        },
        "extraction_details": {
            "registration_plate": registration_plate,
            "brand": brand,
            "model": model,
            "first_registration": first_registration,
            "vin_contextual": vin_contextual,
        },
    }
