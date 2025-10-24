# Semantic Spreadsheet Search

Semantic Spreadsheet Search turns spreadsheet workbooks (Excel, CSV, or Google
Sheets) into a semantic knowledge base that can be queried with natural
language. The pipeline parses raw sheets, enriches every cell with semantic
metadata, builds embeddings and ranking features, and optionally delegates
multi-step reasoning to Google Gemini.

---

## Key Capabilities

- Parse local Excel workbooks, hosted CSVs, or Google Sheets into a common cell
  metadata format (`src/parser/*`).
- Enrich metadata with inferred concepts, formulas, value types, and embeddings
  for downstream semantic matching (`src/semantic/*`).
- Answer free-form questions by combining synonym expansion, embedding search,
  formula-aware aggregation, and ranking heuristics (`src/semantic/query_processing.py`).
- Generate reasoning summaries and explanations via Gemini when configured
  (`src/reasoning/multi_step_reasoner.py`).
- Persist enriched data to `metadata_enriched.json` for inspection, reuse, or
  offline experimentation.

---

## Repository Layout

```
semantic-spreadsheet-search/
├── config/
│   ├── __init__.py               # Marks package for config utilities
│   ├── config.yaml               # Global runtime knobs (thresholds, defaults)
│   ├── gemini_config.py          # Gemini client bootstrap + env loading
│   └── logging.yaml              # Standard logging formatters/handlers
├── data/                         # Optional local spreadsheets (gitignored)
├── src/
│   ├── __init__.py               # Allows `src` to be imported as a package
│   ├── main.py                   # CLI entry point (parse → enrich → query loop)
│   ├── output/                   # Generated artifacts (ignored by git)
│   ├── parser/
│   │   ├── __init__.py           # Exposes parser subpackage
│   │   ├── excel_parser.py       # Wraps openpyxl for XLSX ingest
│   │   ├── gsheet_parser.py      # Google Sheets fetch via service account
│   │   └── metadata_builder.py   # Normalizes raw cells into metadata dicts
│   ├── reasoning/
│   │   ├── answer_generator.py   # Gemini response assembly helpers
│   │   └── multi_step_reasoner.py# Orchestrates Gemini prompts over top-K hits
│   ├── semantic/
│   │   ├── __init__.py
│   │   ├── aggregation.py        # Intent-aware aggregation (sum/avg)
│   │   ├── concepts.py           # Concept families + synonyms catalogue
│   │   ├── embedding_utils.py    # Deterministic embedding + cosine helpers
│   │   ├── embeddings.py         # SentenceTransformer loading + encoders
│   │   ├── filters.py            # Post-filtering utilities for matched cells
│   │   ├── formula_parser.py     # Formula evaluation/interpretation utilities
│   │   ├── query_processing.py   # Main semantic query engine & intent detection
│   │   ├── ranker.py             # Semantic ranker combining features/embeddings
│   │   ├── semantic_enricher.py  # Adds concept tags, formula text, structure
│   │   └── tagging.py            # Concept assignment using embeddings/synonyms
│   └── utils/
│       ├── __init__.py
│       └── similarity.py         # Numpy cosine similarity helper
├── requirements.txt              # Runtime dependencies (mirrors pyproject)
├── setup.py                      # Legacy packaging entry for editable installs
├── pyproject.toml                # Modern packaging config + dependency pinning
├── metadata_enriched.json        # Generated enrichment snapshot (gitignored)
└── venv/                         # Local virtualenv (optional, gitignored)
```

---

## Getting Started

📄 Documentation: [Assignment Requirements & Approach](https://docs.google.com/document/d/1tvMUVZ3pnruQO1OIFXdjT6WGEchbsACo1T0kWpQpmng/edit?usp=sharing)

### Prerequisites

- Python 3.9 (the bundled `venv` targets 3.9).
- Access to Hugging Face for downloading `sentence-transformers/all-MiniLM-L6-v2`
  (used for embeddings). Offline mode is supported if the model is cached.
- (Optional) Google Cloud service account credentials for Google Sheets access
  at `credentials/service_account.json`.
- (Optional) Gemini API key via `GOOGLE_API_KEY` for reasoning mode.

### Environment Setup

1.  **Create a virtual environment:**

    ```bash
    python3 -m venv venv
    ```

2.  **Activate the virtual environment:**

    - On macOS and Linux:
      ```bash
      source venv/bin/activate
      ```
    - On Windows:
      ```bash
      venv\Scripts\activate
      ```

3.  **Install the required packages:**

    ```bash
    pip install -r requirements.txt
    ```

### Credentials & API Keys

1. **Google Sheets service account**
   - In Google Cloud Console create a service account and generate a JSON key.
   - Save the key as `credentials/service_account.json` (create the folder if it
     does not exist).
   - Open the JSON file and note the `client_email` field; share any Google Sheet
     you want to query with that email as **Viewer**.
2. **Gemini API key**
   - Visit [Google AI Studio](https://aistudio.google.com/), create a Gemini API
     key, and store it in a local `.env` file at the project root:
     ```bash
     echo "GEMINI_API_KEY=your-key" >> .env
     ```
   - The CLI automatically picks up this variable via `config/gemini_config.py`.

> Tip: If you rebuild the virtual environment, re-run `source venv/bin/activate`
> followed by `pip install -r requirements.txt` to restore dependencies.

### Running the CLI

```bash
# Use the default Google Sheet (configured in main.py)
python src/main.py

# Or pass a specific source
python src/main.py ./data/sample.xlsx          # Local Excel
python src/main.py https://host/data.csv       # Remote CSV
python src/main.py "https://docs.google.com/..."  # Google Sheet
```

### Runtime Data Flow

Once the CLI starts, it progresses through a fixed pipeline:

1. **Input Detection** (`src/main.py`)
   - Determines whether the argument is a Google Sheet, remote CSV, or local
     Excel path (defaults to the configured Sheet if none provided).
2. **Workbook Parsing** (`src/parser/excel_parser.py`, `gsheet_parser.py`)
   - Loads worksheets via the relevant parser and exposes an iterator over
     cells, formulas, and header structures.
3. **Metadata Construction** (`src/parser/metadata_builder.py`)
   - Walks every cell to build dictionaries containing sheet name, cell
     reference, header hierarchy, formula, dependencies, inferred data type, and
     raw value.
4. **Semantic Enrichment** (`src/semantic/semantic_enricher.py`)
   - Adds concept tags, formula descriptions, sheet-domain hints, and leverage
     `formula_parser` to compute formula outputs when possible.
5. **Embedding Generation** (`src/semantic/embeddings.py`)
   - Encodes each enriched cell with `SentenceTransformer` so downstream query
     matching can use semantic similarity.
6. **Artifact Persistence** (`src/main.py`)
   - Writes the enriched list to `metadata_enriched.json` for inspection and
     reuse, and prints per-sheet summaries in the terminal.
7. **Gemini Initialisation (optional)** (`config/gemini_config.py`)
   - Attempts to create a Gemini client using `GEMINI_API_KEY`; if unavailable,
     the app continues with semantic search only.
8. **Interactive Query Loop** (`src/semantic/query_processing.py`)
   - For each user query: expands synonyms, detects intent, filters cells via
     cosine similarity, computes derived formulas, aggregates where needed, and
     ranks results with the semantic ranker. Top matches are printed.
9. **Reasoning & Insights** (`src/reasoning/multi_step_reasoner.py`)
   - Optionally sends the query and top-K context to Gemini for a narrative
     answer; also computes lightweight local insights such as revenue growth for
     relevant intents.

---

## Core Components

### Parsers (`src/parser/`)

- `excel_parser.py`: wraps `openpyxl` for structured Excel access.
- `gsheet_parser.py`: pulls Google Sheets via service account credentials and
  normalizes them into the same metadata schema.
- `metadata_builder.py`: converts raw cells into rich metadata dictionaries
  capturing sheet, cell coordinates, values, headers, formulas, dependencies,
  and inferred types.

### Semantic Enrichment (`src/semantic/`)

- `semantic_enricher.py`: orchestrates concept tagging, formula text
  extraction, and adds high-level business context to each cell.
- `embeddings.py`: loads `SentenceTransformer` and generates embeddings for
  cells and queries. Requires network access the first time the model is used.
- `tagging.py`: assigns semantic concepts using embedding similarity and
  synonym dictionaries (`concepts.py`). Uses `embedding_utils.py` to share
  deterministic embedding helpers across modules.
- `formula_parser.py` & `aggregation.py`: compute derived metrics and perform
  intent-aware aggregation (sum, average, etc.).
- `filters.py`: apply thresholds and other quality gates before ranking.
- `query_processing.py`: main query engine combining synonym expansion, intent
  detection, embedding similarity, formula detection, and ranking via
  `semantic.ranker.Ranker`.

### Reasoning (`src/reasoning/`)

- `multi_step_reasoner.py`: orchestrates Gemini prompts using top-K semantic
  matches to produce narrative answers or calculations not handled by the
  semantic layer alone.
- `answer_generator.py`: helper utilities for constructing Gemini responses.

### Utilities & Config

- `config/gemini_config.py`: loads `GOOGLE_API_KEY`, creates Gemini client, and
  exposes safe defaults when the key is missing.
- `config/config.yaml` & `logging.yaml`: store runtime tunables and logging
  formats (used by parsers and semantic modules).
- `utils/`: shared helpers such as `similarity.py` (cosine similarity),
  `logging_utils.py`, and file/constant utilities.

---

### Common Extension Points

- **Synonyms & Intent**: extend the synonym map in
  `semantic/query_processing.py` or add new intent keywords in `detect_intent`.
- **Thresholds**: adjust `similarity_threshold` in `process_query` or tweak
  ranker weights inside `semantic/ranker.py`.
- **Concept Models**: refine concept families and synonyms via
  `semantic/concepts.py` to improve tagging accuracy.
- **Reasoning**: customize Gemini prompt templates in
  `reasoning/multi_step_reasoner.py` or swap the LLM integration entirely.

### Generated Artifacts

- `metadata_enriched.json`: produced on each run; contains the enriched cell
  metadata and embeddings. Safe to delete; regenerated automatically.
- `src/output/`: optional directory for experimental outputs (ignored by git).

---
