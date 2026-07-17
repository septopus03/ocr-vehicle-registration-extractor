from __future__ import annotations

from typing import Any


def create_review_status(
    document: dict[str, Any],
    vehicle: dict[str, Any],
) -> dict[str, Any]:
    reasons: list[str] = []

    if not document["is_technical_document"]:
        reasons.append("Dokument nebol identifikovaný ako technický preukaz.")

    if not vehicle["vin"]:
        reasons.append("VIN nebolo nájdené.")
    elif not vehicle["validation"]["vin"]["valid"]:
        reasons.append("VIN nemá platný formát.")

    vin_global = vehicle["validation"].get("vin_global_value")
    vin_contextual = vehicle["validation"].get("vin_contextual_value")

    if vin_global and vin_contextual and vin_global != vin_contextual:
        reasons.append("Dve metódy našli rozdielne VIN.")

    if not vehicle["registration_plate"]:
        reasons.append("Registračná značka nebola nájdená.")
    if not vehicle["brand"]:
        reasons.append("Značka vozidla nebola nájdená.")
    if not vehicle["model"]:
        reasons.append("Model vozidla nebol nájdený.")
    if not vehicle["first_registration_year"]:
        reasons.append("Rok prvej registrácie nebol nájdený.")

    return {
        "required": bool(reasons),
        "status": "manual_review" if reasons else "processed",
        "reasons": reasons,
    }
