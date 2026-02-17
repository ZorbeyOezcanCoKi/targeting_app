# Targeting App

Geo-Targeting-Tool für politische und Marketing-Kampagnen in Deutschland. Erstellt PLZ-basierte Zielgruppen anhand von Demografie, Wahlergebnissen, Wirtschaftsdaten und mehr -- exportierbar für Meta Ads, Google Ads und TikTok Ads.

## Features

- **Geo-Crosswalk**: Mapping zwischen PLZ, Gemeinde, Kreis, Bundesland, NUTS-Region und Wahlkreis (12.800+ Einträge)
- **Kriterien-Filter**: Kombiniere beliebig viele Filter (AND/OR) aus den Kategorien:
  - Geografie (Bundesland, Kreis, PLZ, Wahlkreis)
  - Demografie (Altersgruppen, Ausländeranteil)
  - Wirtschaft (Einkommen, Arbeitslosenquote, BIP)
  - Bildung (Abitur-, Hauptschul-, Realschulanteil)
  - Wahlergebnisse BTW 2025 (CDU, SPD, Grüne, AfD, FDP, Linke, BSW)
- **Export**: PLZ-Listen als CSV, Meta Ads Format, Google Ads Format, TikTok Ads Format
- **Kartenvisualisierung**: Interaktive Karte der Zielgruppe
- **Frontend**: Streamlit-basierte Web-Oberfläche

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Frontend**: Streamlit (6 Seiten)
- **Datenquellen**: OpenPLZ API, Destatis Gemeindeverzeichnis, Bundeswahlleiterin, GENESIS/Regionaldatenbank, Google Trends

## Projektstruktur

```
targeting_app/
├── app/
│   ├── api/              # FastAPI-Routen (Geo, Targeting, Export, Data)
│   ├── data_sources/     # API-Clients (GENESIS, BA, Google Trends, etc.)
│   ├── db/               # SQLAlchemy Models + DB-Setup
│   ├── export/           # Export-Formatter (Meta, Google, TikTok)
│   ├── geo/              # Geo-Crosswalk-Engine
│   ├── models/           # Pydantic-Modelle
│   ├── targeting/        # Targeting-Engine + Kriterien-Definitionen
│   ├── config.py         # Settings (aus .env)
│   └── main.py           # FastAPI-App
├── frontend/
│   ├── app.py            # Streamlit-Hauptseite
│   └── pages/            # 6 Streamlit-Unterseiten
├── scripts/
│   └── setup_data.py     # Daten-Pipeline (einmalig ausführen)
├── data/                 # Datenverzeichnis (nicht im Git)
│   ├── raw/              # Heruntergeladene Rohdaten
│   ├── processed/        # Verarbeitete Daten
│   ├── cache/            # Cache
│   └── targeting_app.db  # SQLite-Datenbank
├── .env.example          # Vorlage für Umgebungsvariablen
├── pyproject.toml
└── requirements.txt
```

## Setup-Anleitung

### Voraussetzungen

- Python 3.11+
- Git

### 1. Repository klonen

```bash
git clone <REPO_URL>
cd targeting_app
```

### 2. Virtual Environment erstellen

```bash
python -m venv .venv
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate    # Windows
```

### 3. Dependencies installieren

```bash
pip install -r requirements.txt
```

### 4. API-Credentials einrichten

```bash
cp .env.example .env
```

Die `.env`-Datei mit eigenen Credentials ausfüllen. **Mindestens benötigt** für volle Daten:

| Variable | Wo registrieren | Wofür |
|----------|----------------|-------|
| `GENESIS_USERNAME` / `GENESIS_PASSWORD` | [GENESIS-Online](https://www-genesis.destatis.de/genesis/online) -> "Registrieren" | Demografie-Daten (Alter/Geschlecht pro Kreis) |
| `REGIONALDATENBANK_USERNAME` / `REGIONALDATENBANK_PASSWORD` | [Regionalstatistik](https://www.regionalstatistik.de/genesis/online) -> "Registrieren" | Einkommensdaten pro Kreis |

> Die Registrierung ist kostenlos. Ohne diese Credentials werden Demografie- und Einkommensdaten aus der Bundeswahlleiterin-Strukturdaten (weniger granular) geladen.

### 5. Destatis Gemeindeverzeichnis herunterladen (manuell)

Die Datei muss manuell heruntergeladen werden, da Destatis keinen direkten Download-Link bereitstellt:

1. Gehe zu https://www.destatis.de/DE/Themen/Laender-Regionen/Regionales/Gemeindeverzeichnis/_inhalt.html
2. Lade die **"GV100AD"** Excel-Datei herunter (Alle politisch selbstständigen Gemeinden)
3. Speichere sie als `data/raw/gemeindeverzeichnis.xlsx`:

```bash
mkdir -p data/raw
# Datei manuell nach data/raw/gemeindeverzeichnis.xlsx verschieben
```

### 6. Daten laden

Das Setup-Skript lädt alle Daten, baut die Crosswalk-Tabelle und befüllt die Datenbank:

```bash
python -m scripts.setup_data
```

Dieser Schritt:
- Holt PLZ-Gemeinde-Zuordnungen von der OpenPLZ API (~12.800 Einträge)
- Reichert die Crosswalk-Tabelle mit Kreis-Namen, Bevölkerung und Koordinaten an (aus Gemeindeverzeichnis)
- Lädt Wahlkreis-Zuordnungen von der Bundeswahlleiterin
- Berechnet NUTS2-Codes
- Lädt BTW 2025 Wahlergebnisse (kerg2.csv)
- Lädt Strukturdaten (Arbeitslosenquote, Ausländeranteil, Bildung, BIP)
- Holt Demografie-Daten via GENESIS API (falls Credentials vorhanden)
- Holt Einkommensdaten via Regionaldatenbank (falls Credentials vorhanden)
- Holt Google Trends (optional, kann rate-limited sein)

**Dauer**: ca. 5-10 Minuten (abhängig von API-Geschwindigkeit).

### 7. App starten

**Streamlit-Frontend** (empfohlen):

```bash
streamlit run frontend/app.py
```

Öffnet automatisch http://localhost:8501

**FastAPI-Backend** (optional, für API-Nutzung):

```bash
uvicorn app.main:app --reload
```

API-Docs unter http://localhost:8000/docs

## Nutzung

### Zielgruppe erstellen

1. Gehe zu **"Zielgruppe bauen"** (Seite 3)
2. Wähle Kategorie + Feld + Operator + Wert
3. Füge beliebig viele Kriterien hinzu
4. Wähle AND (alle müssen zutreffen) oder OR (mindestens eins)
5. Klicke **"Vorschau"**

### Beispiel-Queries

| Query | Erwartetes Ergebnis |
|-------|-------------------|
| Bundesland = Berlin | 191 PLZ |
| Bundesland = Berlin AND Arbeitslosenquote > 4% | 191 PLZ (Berlin hat 9,7%) |
| AfD Zweitstimme > 30% | PLZ in Wahlkreisen mit AfD > 30% |
| Abitur > 40% AND Einkommen > 25.000 EUR | Gut gebildete, wohlhabende Regionen |
| Ausländeranteil > 20% | Regionen mit hohem Ausländeranteil |

### Export

1. Gehe zu **"Exportieren"** (Seite 5)
2. Wähle Format: Meta Ads, Google Ads, TikTok Ads, oder CSV
3. PLZ-Liste herunterladen
4. Im Ads Manager unter "Standorte in großen Mengen hinzufügen" einfügen

## Datenquellen

| Datenquelle | Typ | Inhalt |
|------------|-----|--------|
| [OpenPLZ API](https://openplzapi.org/de) | API | PLZ-Gemeinde-Zuordnung |
| [Destatis Gemeindeverzeichnis](https://www.destatis.de) | Excel | Kreis-Namen, Bevölkerung, Koordinaten |
| [Bundeswahlleiterin](https://www.bundeswahlleiterin.de) | CSV | BTW 2025 Ergebnisse, Wahlkreis-Zuordnung, Strukturdaten |
| [GENESIS/Regionaldatenbank](https://www.regionalstatistik.de) | API | Demografie, Einkommen (Kreis-Ebene) |
| [Google Trends](https://trends.google.com) | API (pytrends) | Suchinteressen pro Bundesland |

## Datenbank-Tabellen

| Tabelle | Zeilen | Inhalt |
|---------|--------|--------|
| `geo_crosswalk` | ~12.800 | PLZ <-> Gemeinde <-> Kreis <-> NUTS <-> Wahlkreis |
| `demographics` | 400 | Altersgruppen, Ausländeranteil pro Kreis |
| `economics` | 400 | Einkommen, Arbeitslosenquote, BIP pro Kreis |
| `education` | 400 | Schulabschlüsse pro Kreis |
| `election_results` | ~12.000 | BTW 2025 Erst-/Zweitstimmen pro Wahlkreis+Partei |
| `trends_data` | ~200 | Google Trends Scores pro Bundesland+Keyword |

## Troubleshooting

**`setup_data.py` bricht bei GENESIS ab:**
- Prüfe, ob `.env` korrekt ausgefüllt ist
- GENESIS-Credentials werden in `~/.pystatis/config.ini` gespeichert
- Ohne Credentials werden nur Strukturdaten geladen (weniger granular, aber funktional)

**App zeigt 0 Ergebnisse:**
- Prüfe auf der **Datenstatus**-Seite, welche Datenquellen geladen sind
- Führe `python -m scripts.setup_data` erneut aus

**Google Trends schlägt fehl:**
- pytrends ist rate-limited (~10 Anfragen/Minute)
- Bei Fehler: Trends-Daten sind optional und nicht kritisch
