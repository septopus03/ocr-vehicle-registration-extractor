from __future__ import annotations

import json
import sqlite3
from typing import Any

from config import DATABASE_FILE
from text_utils import compact_text


def connect_database() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with connect_database() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT UNIQUE NOT NULL,
                source_filename TEXT NOT NULL,
                vin TEXT,
                registration_plate TEXT,
                brand TEXT,
                model TEXT,
                first_registration_date TEXT,
                first_registration_year INTEGER,
                document_type TEXT,
                status TEXT NOT NULL,
                review_reasons TEXT,
                raw_ocr_text TEXT,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def save_to_database(result: dict[str, Any]) -> None:
    vehicle = result["vehicle"]
    review = result["manual_review"]

    with connect_database() as connection:
        connection.execute(
            """
            INSERT INTO vehicles (
                document_id, source_filename, vin, registration_plate,
                brand, model, first_registration_date,
                first_registration_year, document_type, status,
                review_reasons, raw_ocr_text, result_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result["document_id"],
                result["source_filename"],
                vehicle["vin"],
                vehicle["registration_plate"],
                vehicle["brand"],
                vehicle["model"],
                vehicle["first_registration_date"],
                vehicle["first_registration_year"],
                result["document"]["document_type"],
                review["status"],
                json.dumps(review["reasons"], ensure_ascii=False),
                result["raw_ocr_text"],
                json.dumps(result, ensure_ascii=False),
                result["created_at"],
            ),
        )


def update_vehicle(
    document_id: str,
    vin: str | None,
    registration_plate: str | None,
    brand: str | None,
    model: str | None,
    first_registration_year: int | None,
) -> None:
    with connect_database() as connection:
        row = connection.execute(
            "SELECT result_json FROM vehicles WHERE document_id = ?",
            (document_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Záznam neexistuje.")

        result = json.loads(row["result_json"])
        result["vehicle"]["vin"] = vin
        result["vehicle"]["registration_plate"] = registration_plate
        result["vehicle"]["brand"] = brand
        result["vehicle"]["model"] = model
        result["vehicle"]["first_registration_year"] = first_registration_year
        result["manual_review"]["status"] = "manually_corrected"
        result["manual_review"]["required"] = False
        result["manual_review"]["reasons"] = []

        connection.execute(
            """
            UPDATE vehicles
            SET vin = ?, registration_plate = ?, brand = ?, model = ?,
                first_registration_year = ?, status = ?,
                review_reasons = ?, result_json = ?
            WHERE document_id = ?
            """,
            (
                compact_text(vin) if vin else None,
                compact_text(registration_plate) if registration_plate else None,
                brand,
                model,
                first_registration_year,
                "manually_corrected",
                "[]",
                json.dumps(result, ensure_ascii=False),
                document_id,
            ),
        )


def search_database(
    vin: str | None = None,
    plate: str | None = None,
    brand: str | None = None,
    model: str | None = None,
    year: int | None = None,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    parameters: list[Any] = []

    if vin:
        conditions.append("vin = ?")
        parameters.append(compact_text(vin))
    if plate:
        conditions.append("registration_plate = ?")
        parameters.append(compact_text(plate))
    if brand:
        conditions.append("UPPER(brand) LIKE ?")
        parameters.append(f"%{brand.upper()}%")
    if model:
        conditions.append("UPPER(model) LIKE ?")
        parameters.append(f"%{model.upper()}%")
    if year:
        conditions.append("first_registration_year = ?")
        parameters.append(year)

    query = """
        SELECT document_id, source_filename, vin, registration_plate,
               brand, model, first_registration_date,
               first_registration_year, status, created_at
        FROM vehicles
    """
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY id DESC"

    with connect_database() as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]


def delete_vehicle(document_id: str) -> None:
    with connect_database() as connection:
        connection.execute(
            "DELETE FROM vehicles WHERE document_id = ?",
            (document_id,),
        )
