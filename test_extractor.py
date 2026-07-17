import json
from pathlib import Path

from extractor import extract_vehicle_data

sample = json.loads(
    Path("test_data/technicky_preukaz_result_original.json").read_text(encoding="utf-8")
)
result = extract_vehicle_data(sample["raw_ocr_text"], sample["ocr_lines"])

assert result["vin"] == "JKAEX650KKDA24273", result
assert result["brand"] == "KAWASAKI", result
assert result["model"] == "Ninja 650 ABS", result
assert result["first_registration_year"] is None, result

print("OK")
print(json.dumps({
    "vin": result["vin"],
    "brand": result["brand"],
    "model": result["model"],
    "first_registration_year": result["first_registration_year"],
}, ensure_ascii=False, indent=2))
