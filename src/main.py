# src/main.py

import os
import sys
import json
import pandas as pd
import requests
from io import StringIO
from collections import defaultdict
import re

# --- Local project imports ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Step 1–2 modules
from parser.excel_parser import ExcelParser
from parser.metadata_builder import MetadataBuilder
from parser.gsheet_parser import GSheetParser
from semantic.formula_parser import compute_formula
from semantic.tagging import tag_concept, context_aware_tag
from semantic.embeddings import generate_embeddings

# Step 3 semantic query processing
from semantic.query_processing import process_query

# Step 4 Gemini Reasoning
from config.gemini_config import setup_gemini
from reasoning.multi_step_reasoner import multi_step_reasoner

# --- Use SemanticEnricher ---
from semantic.semantic_enricher import SemanticEnricher

DEFAULT_GSHEET_URL = "https://docs.google.com/spreadsheets/d/1DOALSIZwH5Vf8IFOyqCHjUv-2rIQWKnbBAvT2tkikj4/edit?gid=0#gid=0"

# -----------------------------
# ---- Local / CSV / GSheet ----
# -----------------------------
def parse_local(path):
    parser = ExcelParser(path, read_values_only=False)
    parser.load()
    builder = MetadataBuilder(parser)
    return builder.build()

def parse_csv_url(url, sheet_name="PublishedCSV"):
    resp = requests.get(url)
    resp.raise_for_status()
    csv_text = resp.content.decode('utf-8')
    df = pd.read_csv(StringIO(csv_text), header=None)

    class Simple:
        def __init__(self, df):
            self.dataframes = {sheet_name: df}
            self.sheets = {sheet_name: None}
        def get_sheet_names(self): return [sheet_name]
        def iter_cells(self, sheet):
            for r_idx, row in df.iterrows():
                for c_idx, val in enumerate(row):
                    class C:
                        def __init__(self, v): self.value = v; self.data_type = None
                    yield C(val), r_idx, c_idx

    parser_like = Simple(df)
    builder = MetadataBuilder(parser_like)
    return builder.build()

def parse_gsheet(url, service_account_file="credentials/service_account.json"):
    if not os.path.exists(service_account_file):
        raise FileNotFoundError(
            "Google Sheets parsing requires credentials/service_account.json. "
            "Create a Google Cloud service account, download the JSON key, and "
            "place it at that path (see README)."
        )
    parser = GSheetParser(service_account_file, url)
    parser.connect()
    parser.parse_all_sheets()
    return parser.extract_metadata()

# -----------------------------
# ---- Semantic Enrichment ----
# -----------------------------
def enrich_metadata(metadata):
    # Use SemanticEnricher for formula_text and concept
    enricher = SemanticEnricher(metadata)
    enriched = enricher.enrich()

    # Compute formula results if possible (attempt, but compute_formula is conservative)
    for cell in enriched:
        if cell.get("formula") and cell.get("formula_result") is None:
            try:
                val = compute_formula([cell], cell["formula"])
                cell["formula_result"] = val
            except Exception:
                cell["formula_result"] = cell.get("formula_result", None)

    # Generate embeddings
    return generate_embeddings(enriched)

def group_by_sheet(metadata):
    grouped = defaultdict(list)
    for cell in metadata:
        grouped[cell["sheet"]].append(cell)
    return dict(grouped)

# -----------------------------
# ---- Utility Functions ----
# -----------------------------
def get_numeric_value(cell):
    val = cell.get("value")
    if isinstance(val, (int, float)):
        return val
    if "formula_result" in cell and isinstance(cell["formula_result"], (int, float)):
        return cell["formula_result"]
    try:
        return float(val)
    except:
        return None

def compute_revenue_growth(metadata):
    rev_cells = [c for c in metadata if c.get("concept") == "Revenue" and isinstance(c.get("value"), (int, float))]
    if len(rev_cells) < 2:
        return "Not enough revenue data to calculate growth."
    rev_cells.sort(key=lambda x: (x.get("row_idx", 0), x.get("col_idx", 0)))
    prev = rev_cells[0]["value"]
    curr = rev_cells[1]["value"]
    try:
        growth = ((curr - prev) / prev) * 100
        return f"Revenue growth: {growth:.2f}%"
    except Exception as e:
        return f"Could not compute growth: {e}"

# -----------------------------
# ---- CLI Entry Point ----
# -----------------------------
def main():
    if len(sys.argv) < 2:
        print("No input provided. Defaulting to configured Google Sheet...")
        target = DEFAULT_GSHEET_URL
    else:
        target = sys.argv[1]

    # Detect input type
    if "docs.google.com/spreadsheets" in target:
        print("Parsing Google Sheet URL...")
        metadata = parse_gsheet(target)
    elif target.startswith("http"):
        print("Parsing CSV URL...")
        metadata = parse_csv_url(target)
    elif os.path.exists(target):
        print("Parsing local Excel file...")
        metadata = parse_local(target)
    else:
        print("❌ Path not found or unsupported format.")
        sys.exit(1)

    # Enrichment
    print("Enriching metadata with SemanticEnricher and embeddings...")
    enriched = enrich_metadata(metadata)

    grouped = group_by_sheet(enriched)
    print(f"\nParsed and enriched {len(enriched)} cells. Summary by sheet:")
    for sheet_name, cells in grouped.items():
        print(f"\n📄 Sheet: {sheet_name} ({len(cells)} cells)")
        for cell in cells[:5]:
            emb_len = len(cell.get("embedding", []))
            print(f"  Cell: {cell['cell']}, Concept: {cell['concept']}, "
                  f"Family: {cell.get('concept_family')}, Type: {cell['data_type']}, "
                  f"Formula text: {cell.get('formula_text')}, Embedding length: {emb_len}, "
                  f"Formula Result: {cell.get('formula_result')}")

    # Save enriched metadata
    with open("metadata_enriched.json", "w") as f:
        json.dump(enriched, f, indent=2, default=str)
    print("\n✅ Enriched metadata saved to metadata_enriched.json")

    # Initialize Gemini
    try:
        gemini_model = setup_gemini()
        print("✅ Gemini model initialized successfully.")
    except Exception as e:
        print(f"⚠️ Warning: Gemini not initialized ({e}). Only semantic search will work.")
        gemini_model = None

    # Interactive Query Loop
    while True:
        user_query = input("\nEnter your query (or 'exit' to quit): ").strip()
        if user_query.lower() in ["exit", "quit"]:
            print("👋 Exiting...")
            break

        # You can optionally pass a domain to process_query, e.g., query_domain="Finance"
        results, intent = process_query(user_query, enriched, verbose=False)

        if not results:
            print(f"\nQuery Intent Detected: {intent}")
            print("⚠️ No semantic matches found. Try different phrasing or check headers (e.g., 2023/Q1).")
            continue

        print(f"\n🧩 Query Intent Detected: {intent}")
        print(f"Top {min(10, len(results))} matching results:")
        for res in results[:10]:
            print(f"  Sheet: {res.get('sheet')}, Cell: {res.get('cell')}, "
                  f"Concept: {res.get('concept')}, Family: {res.get('concept_family')}, "
                  f"Value: {res.get('value')}, Formula: {res.get('formula')}, "
                  f"FormulaResult: {res.get('formula_result')}, "
                  f"Similarity: {round(res.get('similarity', 0), 3)}, RankScore: {res.get('rank_score', 'N/A')}")

        # Show concept-family graph summary for top result (if available)
        top0 = results[0]
        graph_summary = top0.get("_concept_graph_summary")
        if graph_summary:
            print("\n🔗 Concept family summary (counts across sheets):")
            for fam, cnt in graph_summary.items():
                print(f"   {fam}: {cnt} items")

        # Context for reasoning (top-k)
        top_k = [
            {
                "sheet": r.get("sheet"),
                "cell": r.get("cell"),
                "value": r.get("value"),
                "concept": r.get("concept"),
                "formula": r.get("formula"),
                "formula_result": r.get("formula_result"),
                "temporal_context": r.get("temporal_context"),
                "similarity": r.get("similarity"),
                "rank_score": r.get("rank_score")
            }
            for r in results[:10]
        ]

        # Gemini reasoning
        print("\n🧠 Using Gemini for multi-step reasoning...\n")
        response = multi_step_reasoner(
            query=user_query,
            intent=intent,
            context=top_k,
            model=gemini_model,
            metadata=enriched
        )

        # Compute automatic numeric growth insights
        if intent == "growth_metric":
            growth_insight = compute_revenue_growth(enriched)
            print("\n📊 Automatic Revenue Growth Insight:")
            print(growth_insight)

        print("\n✨ Gemini / Reasoning Output:\n", response)

if __name__ == "__main__":
    main()
