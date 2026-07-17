from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from config import SUPPORTED_FORMATS
from database import (
    delete_vehicle,
    initialize_database,
    search_database,
    update_vehicle,
)
from processor import process_document


st.set_page_config(
    page_title="OCR technických preukazov",
    page_icon="🚗",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem;}
    div[data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,.25);
        border-radius: 12px;
        padding: 14px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def show_value(value: Any) -> str:
    return "Nenájdené" if value in (None, "") else str(value)


def save_uploaded_file(uploaded_file: Any) -> Path:
    directory = Path(tempfile.mkdtemp(prefix="vehicle_ocr_"))
    path = directory / uploaded_file.name
    path.write_bytes(uploaded_file.getbuffer())
    return path


def show_result(result: dict[str, Any]) -> None:
    document = result["document"]
    vehicle = result["vehicle"]
    review = result["manual_review"]
    validation = vehicle["validation"]

    if not document["is_technical_document"]:
        st.error("Dokument nebol spoľahlivo identifikovaný ako technický preukaz.")
    elif review["required"]:
        st.warning("Dokument bol spracovaný, ale vyžaduje manuálnu kontrolu.")
    else:
        st.success("Dokument bol úspešne spracovaný.")

    st.subheader("Extrahované údaje")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("VIN", show_value(vehicle["vin"]))
    c2.metric("Registračná značka", show_value(vehicle["registration_plate"]))
    c3.metric("Značka", show_value(vehicle["brand"]))
    c4.metric("Model", show_value(vehicle["model"]))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Dátum prvej registrácie", show_value(vehicle["first_registration_date"]))
    c2.metric("Rok prvej registrácie", show_value(vehicle["first_registration_year"]))
    c3.metric("Typ dokumentu", show_value(document["document_type"]))
    c4.metric("Istota identifikácie", f"{document['confidence'] * 100:.0f} %")

    st.subheader("Kontrola a validácia")
    c1, c2, c3 = st.columns(3)
    c1.success("VIN bolo nájdené.") if vehicle["vin"] else c1.error("VIN nebolo nájdené.")
    c2.success("VIN má platný formát.") if validation["vin"]["valid"] else c2.error("VIN nemá platný formát.")
    c3.success("Dvojitá kontrola VIN prešla.") if validation["vin_double_check_passed"] else c3.warning("Dvojitá kontrola VIN neprešla.")

    if review["reasons"]:
        st.markdown("#### Dôvody manuálnej kontroly")
        for reason in review["reasons"]:
            st.warning(reason)

    st.subheader("Manuálna oprava údajov")
    with st.form("manual_correction"):
        row1 = st.columns(3)
        corrected_vin = row1[0].text_input("VIN", value=vehicle["vin"] or "")
        corrected_plate = row1[1].text_input("Registračná značka", value=vehicle["registration_plate"] or "")
        corrected_year = row1[2].text_input(
            "Rok prvej registrácie",
            value=str(vehicle["first_registration_year"] or ""),
        )
        row2 = st.columns(2)
        corrected_brand = row2[0].text_input("Značka", value=vehicle["brand"] or "")
        corrected_model = row2[1].text_input("Model", value=vehicle["model"] or "")

        if st.form_submit_button("Uložiť manuálne opravy", type="primary", use_container_width=True):
            year = int(corrected_year) if corrected_year.strip() else None
            update_vehicle(
                document_id=result["document_id"],
                vin=corrected_vin.strip() or None,
                registration_plate=corrected_plate.strip() or None,
                brand=corrected_brand.strip() or None,
                model=corrected_model.strip() or None,
                first_registration_year=year,
            )
            st.success("Opravené údaje boli uložené do databázy.")

    with st.expander("Technické detaily extrakcie"):
        details = vehicle["extraction_details"]
        rows = []
        for name, detail in details.items():
            rows.append({
                "Pole": name,
                "Hodnota": show_value(detail.get("value")),
                "Metóda": show_value(detail.get("method")),
                "OCR istota": show_value(detail.get("confidence")),
                "Zdrojový text": show_value(detail.get("source_text")),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with st.expander("Rozpoznané OCR riadky"):
        st.dataframe(pd.DataFrame(result["ocr_lines"]), use_container_width=True, hide_index=True)

    with st.expander("Rozpoznaný OCR text"):
        st.text_area("OCR", result["raw_ocr_text"], height=350, disabled=True, label_visibility="collapsed")

    with st.expander("Kompletný výsledný JSON"):
        st.json(result)

    json_content = json.dumps(result, ensure_ascii=False, indent=4)
    stem = Path(result["source_filename"]).stem
    c1, c2 = st.columns(2)
    c1.download_button(
        "Stiahnuť JSON",
        json_content,
        file_name=f"{stem}_result.json",
        mime="application/json",
        use_container_width=True,
    )
    c2.download_button(
        "Stiahnuť OCR text",
        result["raw_ocr_text"],
        file_name=f"{stem}_ocr.txt",
        mime="text/plain",
        use_container_width=True,
    )


initialize_database()
if "last_result" not in st.session_state:
    st.session_state.last_result = None

with st.sidebar:
    st.title("OCR vozidiel")
    page = st.radio(
        "Navigácia",
        ["Spracovanie dokumentu", "Databáza vozidiel", "Informácie"],
    )
    st.caption("Aplikácia beží lokálne. Dokumenty sa neposielajú na externý server.")


if page == "Spracovanie dokumentu":
    st.title("Spracovanie technického preukazu")
    st.write("Nahrajte PDF alebo obrázok dokumentu.")

    uploaded_file = st.file_uploader(
        "Vyberte dokument",
        type=[suffix.lstrip(".") for suffix in sorted(SUPPORTED_FORMATS)],
    )

    if uploaded_file:
        suffix = Path(uploaded_file.name).suffix.lower()
        st.info(f"Vybraný súbor: **{uploaded_file.name}**")

        if suffix in {".jpg", ".jpeg", ".png"}:
            st.image(uploaded_file, caption="Náhľad dokumentu", use_container_width=True)

        if st.button("Spracovať dokument", type="primary", use_container_width=True):
            try:
                path = save_uploaded_file(uploaded_file)
                with st.spinner("Prebieha OCR a extrakcia údajov..."):
                    st.session_state.last_result = process_document(str(path))
            except Exception as error:
                st.error(f"Spracovanie zlyhalo: {type(error).__name__}: {error}")
                st.exception(error)

    if st.session_state.last_result:
        st.divider()
        show_result(st.session_state.last_result)


elif page == "Databáza vozidiel":
    st.title("Databáza spracovaných vozidiel")

    with st.form("search_form"):
        r1 = st.columns(3)
        vin = r1[0].text_input("VIN")
        plate = r1[1].text_input("Registračná značka")
        year_text = r1[2].text_input("Rok")
        r2 = st.columns(2)
        brand = r2[0].text_input("Značka")
        model = r2[1].text_input("Model")
        submitted = st.form_submit_button("Vyhľadať", type="primary", use_container_width=True)

    if submitted or st.button("Zobraziť všetky záznamy", use_container_width=True):
        try:
            year = int(year_text) if year_text.strip() else None
            rows = search_database(
                vin=vin.strip() or None,
                plate=plate.strip() or None,
                brand=brand.strip() or None,
                model=model.strip() or None,
                year=year,
            )

            if not rows:
                st.info("Nenašli sa žiadne záznamy.")
            else:
                dataframe = pd.DataFrame(rows)
                st.dataframe(dataframe, use_container_width=True, hide_index=True)
                st.download_button(
                    "Exportovať CSV",
                    dataframe.to_csv(index=False).encode("utf-8-sig"),
                    file_name="vehicles_export.csv",
                    mime="text/csv",
                )

                st.subheader("Odstránenie záznamu")
                selected = st.selectbox(
                    "Vyberte ID dokumentu",
                    [row["document_id"] for row in rows],
                )
                if st.button("Odstrániť vybraný záznam"):
                    delete_vehicle(selected)
                    st.success("Záznam bol odstránený.")
                    st.rerun()
        except ValueError:
            st.error("Rok musí byť celé číslo.")


else:
    st.title("Informácie")
    st.markdown(
        """
        Aplikácia obsahuje:

        - OCR pre PDF, JPG, JPEG a PNG,
        - extrakciu VIN, RZ, značky, modelu a registrácie,
        - validáciu a dvojitú kontrolu VIN,
        - manuálnu opravu extrahovaných údajov,
        - SQLite databázu,
        - vyhľadávanie a export CSV,
        - export výsledkov do JSON a TXT.

        Spustenie:

        ```bash
        streamlit run app.py
        ```
        """
    )
