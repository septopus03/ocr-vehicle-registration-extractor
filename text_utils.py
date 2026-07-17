from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable


def strip_diacritics(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFD", text)
        if unicodedata.category(char) != "Mn"
    )


def normalize_text(text: str) -> str:
    return " ".join(strip_diacritics(text).upper().split())


def compact_text(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", strip_diacritics(text).upper())


def clean_value(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip(" \t:;,-|.")
    return cleaned or None


LABEL_WORDS = [
    "REGISTRACNI ZNACKA",
    "REGISTRACNI CISLO",
    "TOVARNI ZNACKA",
    "OBCHODNI OZNACENI",
    "OBCHODNY NAZOV",
    "DATUM PRVNI REGISTRACE",
    "PRVNI REGISTRACE",
    "DATUM TYPOVEHO SCHVALENIA",
    "IDENTIFIKACNI CISLO VOZIDLA",
    "KATEGORIA",
    "VYROBCA",
    "DRUH",
    "VIN",
    "MODEL",
    "ZNACKA",
    "D.1",
    "D.2",
    "D.3",
]


def looks_like_label(text: str) -> bool:
    normalized = normalize_text(text)
    return any(label in normalized for label in LABEL_WORDS)


def looks_like_noise(text: str) -> bool:
    value = normalize_text(text)
    if not value:
        return True
    if re.fullmatch(r"\d+[./-]?(NIE|ANO)?", value):
        return True
    if re.fullmatch(r"\d+[.]", value):
        return True
    if value in {"NIE", "ANO", "-", "--", "4./NIE", "3.-/NIE"}:
        return True
    return False


def candidate_quality(text: str) -> int:
    score = 0
    if looks_like_label(text):
        score -= 10
    if looks_like_noise(text):
        score -= 10
    if len(text.strip()) >= 2:
        score += 2
    if re.search(r"[A-Za-zÀ-ž]", text):
        score += 3
    if re.search(r"\d", text):
        score += 1
    if len(text) > 45:
        score -= 2
    return score


def _same_line_value(original_line: str, label: str) -> str | None:
    """
    Extract text following a label without relying on character positions
    from a diacritics-stripped string.
    """
    normalized_original = normalize_text(original_line)
    normalized_label = normalize_text(label)
    if normalized_label not in normalized_original:
        return None

    # Prefer separators when present.
    for separator in (":", "=", "–", "—"):
        if separator in original_line:
            candidate = clean_value(original_line.split(separator, 1)[1])
            if candidate:
                return candidate

    # Remove common numeric/field prefix and the matched label words.
    label_words = normalized_label.split()
    original_words = original_line.split()
    normalized_words = [normalize_text(word) for word in original_words]

    for start in range(len(normalized_words)):
        if normalized_words[start:start + len(label_words)] == label_words:
            return clean_value(" ".join(original_words[start + len(label_words):]))
    return None


def extract_near_labels(
    lines: list[dict[str, Any]],
    labels: list[str],
    before_lines: int = 0,
    after_lines: int = 5,
    prefer_before: bool = False,
    validator: Callable[[str], bool] | None = None,
) -> dict[str, Any]:
    normalized_labels = [normalize_text(label) for label in labels]

    for index, line_data in enumerate(lines):
        original_line = str(line_data["text"])
        normalized_line = normalize_text(original_line)

        matching_label = next(
            (label for label in normalized_labels if label in normalized_line),
            None,
        )
        if matching_label is None:
            continue

        same_line_value = _same_line_value(original_line, matching_label)
        if (
            same_line_value
            and not looks_like_label(same_line_value)
            and not looks_like_noise(same_line_value)
            and (validator is None or validator(same_line_value))
        ):
            return {
                "value": same_line_value,
                "confidence": line_data.get("confidence"),
                "method": "same_line",
                "source_text": original_line,
            }

        candidates: list[tuple[int, int, int, dict[str, Any]]] = []

        directions = []
        if prefer_before:
            directions = [(-1, before_lines), (1, after_lines)]
        else:
            directions = [(1, after_lines), (-1, before_lines)]

        for direction_rank, (direction, limit) in enumerate(directions):
            for offset in range(1, limit + 1):
                candidate_index = index + (direction * offset)
                if candidate_index < 0 or candidate_index >= len(lines):
                    break

                candidate = lines[candidate_index]
                candidate_text = clean_value(str(candidate["text"]))
                if not candidate_text:
                    continue
                if validator is not None and not validator(candidate_text):
                    continue

                quality = candidate_quality(candidate_text)
                # Strongly prefer the requested direction and nearby values.
                direction_bonus = 4 if direction_rank == 0 else 0
                distance_bonus = max(0, 5 - offset)
                score = quality + direction_bonus + distance_bonus

                candidates.append(
                    (score, -offset, -direction_rank, candidate)
                )

        candidates.sort(reverse=True, key=lambda item: (item[0], item[1], item[2]))
        for score, _, _, candidate in candidates:
            if score <= 0:
                continue
            return {
                "value": clean_value(str(candidate["text"])),
                "confidence": candidate.get("confidence"),
                "method": (
                    "preceding_line_ranked"
                    if lines.index(candidate) < index
                    else "following_line_ranked"
                ),
                "source_text": candidate["text"],
            }

    return {
        "value": None,
        "confidence": None,
        "method": "not_found",
        "source_text": None,
    }


def extract_after_labels(
    lines: list[dict[str, Any]],
    labels: list[str],
    following_lines: int = 5,
) -> dict[str, Any]:
    return extract_near_labels(
        lines=lines,
        labels=labels,
        before_lines=0,
        after_lines=following_lines,
        prefer_before=False,
    )
