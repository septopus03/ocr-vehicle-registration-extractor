from pathlib import Path
import re

BASE_DIRECTORY = Path(__file__).resolve().parent
DATABASE_FILE = BASE_DIRECTORY / "vehicles.db"
OUTPUT_DIRECTORY = BASE_DIRECTORY / "output"
TEMP_DIRECTORY = BASE_DIRECTORY / "tmp_pages"

SUPPORTED_FORMATS = {".pdf", ".jpg", ".jpeg", ".png"}
MIN_OCR_CONFIDENCE = 0.20

VIN_PATTERN = re.compile(r"(?<![A-Z0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])")
DATE_PATTERN = re.compile(r"\b(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})\b")
YEAR_PATTERN = re.compile(r"\b(?:19|20)\d{2}\b")
CZECH_PLATE_PATTERN = re.compile(r"\b\d[A-Z0-9]{2}\s?\d{4}\b")

DOCUMENT_KEYWORDS = [
    "VOZIDLO",
    "VIN",
    "KATEGÓRIA",
    "KATEGORIA",
    "ZNAČKA",
    "ZNACKA",
    "OBCHODNÝ NÁZOV",
    "OBCHODNY NAZOV",
    "MOTOR A PREVODOVKA",
    "ROZMERY A HMOTNOSTI",
    "TECHNICKÝ PRŮKAZ",
    "OSVĚDČENÍ O REGISTRACI",
    "IDENTIFIKAČNÍ ČÍSLO VOZIDLA",
]
