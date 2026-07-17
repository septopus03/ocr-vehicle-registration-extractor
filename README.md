# OCR technických preukazov

Lokálna Streamlit aplikácia na spracovanie technických preukazov pomocou PaddleOCR.

## 1. Odporúčané prostredie

Python 3.11.

## 2. Vytvorenie virtuálneho prostredia

### macOS / Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### Windows

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
```

## 3. Inštalácia

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Ak už máš funkčné PaddleOCR prostredie, odporúča sa doň doinštalovať iba:

```bash
pip install streamlit pandas
```

## 4. Spustenie

```bash
streamlit run app.py
```

Aplikácia sa otvorí na:

```text
http://localhost:8501
```

## Súbory

- `app.py` – používateľské rozhranie
- `processor.py` – hlavné spracovanie dokumentu
- `ocr_service.py` – PaddleOCR a PDF konverzia
- `extractor.py` – extrakcia údajov
- `validation.py` – manuálna kontrola
- `document_identifier.py` – identifikácia typu dokumentu
- `database.py` – SQLite databáza
- `config.py` – nastavenia
- `vehicles.db` – databáza vytvorená po spustení
- `output/` – JSON a OCR TXT výstupy

## Poznámka

Pri prvom spustení môže PaddleOCR stiahnuť modely. Pred prezentáciou preto aplikáciu aspoň raz spusti s internetovým pripojením.
