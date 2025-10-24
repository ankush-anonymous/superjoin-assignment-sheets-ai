# src/parser/metadata_builder.py
import re
from openpyxl.utils import get_column_letter
from typing import List, Dict, Any
import pandas as pd
from semantic.formula_parser import compute_formula
from semantic.concepts import DOMAINS, CONCEPT_SYNONYMS, get_domain, get_synonyms, get_formula

CELL_REF_REGEX = re.compile(r'([A-Za-z]{1,3}\d+)')  # simple regex for A1 refs

# -----------------------------
# --- Utility Functions -----
# -----------------------------
def detect_data_type(value):
    if value is None:
        return "empty"
    if isinstance(value, str):
        s = value.strip()
        if re.match(r'^\d+(\.\d+)?%$', s):
            return "percentage_text"
        return "text"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, pd.Timestamp):
        return "date"
    return "unknown"

def build_cell_coord(col_idx_zero, row_idx_zero):
    col_letter = get_column_letter(col_idx_zero + 1)
    return f"{col_letter}{row_idx_zero + 1}"

# -----------------------------
# --- Metadata Builder -----
# -----------------------------
class MetadataBuilder:
    def __init__(self, parser, sheet_domain_map: Dict[str, str] = None, read_values_only=False, embed_fn=None):
        """
        parser: instance of ExcelParser (loaded)
        sheet_domain_map: optional mapping of sheet_name -> domain
        read_values_only: if True, ignore formulas and just read cell values
        embed_fn: optional function to precompute embeddings for semantic search
        """
        self.parser = parser
        self.metadata = []
        self.sheet_domain_map = sheet_domain_map or {}
        self.read_values_only = read_values_only
        self.embed_fn = embed_fn

    # --- Formula & Dependency Extraction ---
    def extract_formula(self, cell):
        val = cell.value
        if isinstance(val, str) and val.startswith("="):
            return val
        try:
            if cell.data_type == 'f':
                return val
        except Exception:
            pass
        return None

    def extract_dependencies(self, formula: str) -> List[str]:
        if not formula:
            return []
        refs = CELL_REF_REGEX.findall(formula)
        return sorted(set(refs))

    # --- Header Path / Context ---
    def header_path_for(self, sheet_df, r_idx, c_idx):
        # Hierarchical headers: top 5 rows for column, first 3 columns for row
        path = []
        col_series = sheet_df.iloc[:, c_idx] if c_idx < sheet_df.shape[1] else None
        if col_series is not None:
            for i in range(min(5, len(col_series))):
                v = col_series.iat[i]
                if v and str(v).strip() != "":
                    path.append(str(v).strip())
                    break

        row_series = sheet_df.iloc[r_idx] if r_idx < sheet_df.shape[0] else None
        if row_series is not None:
            for j in range(min(3, len(row_series))):
                v = row_series.iat[j]
                if v and str(v).strip() != "":
                    if str(v).strip() not in path:
                        path.insert(0, str(v).strip())
                    break
        return path or []

    # --- Semantic Region Detection ---
    def detect_semantic_region(self, sheet_name, sheet_df, r_idx, c_idx, cell, formula):
        v = cell.value
        max_row = sheet_df.shape[0]

        # Header / footer
        if r_idx <= 2 and isinstance(v, str):
            return "header"
        if r_idx >= max_row - 2 and isinstance(v, str) and re.search(r'total|sum', v, re.I):
            return "total"

        # Time series detection
        left_col_val = sheet_df.iat[r_idx,0] if sheet_df.shape[1] > 0 and r_idx < sheet_df.shape[0] else None
        if left_col_val and (isinstance(left_col_val, str) and re.search(r'\d{4}-\d{2}|\w+ \d{4}|\w+ \d{2}', str(left_col_val))):
            return "time_series"

        # Formula type detection
        if formula:
            f_upper = formula.upper()
            if re.search(r'SUM|AVERAGE', f_upper):
                return "aggregation"
            if re.search(r'IF|SUMIF|COUNTIF', f_upper):
                return "conditional"
            if re.search(r'VLOOKUP|INDEX|MATCH|XLOOKUP', f_upper):
                return "lookup"
            if re.search(r'/|%', f_upper):
                return "ratio"

        return "table_body"

    # --- Concept & Domain Detection ---
    def detect_concept_domain(self, value):
        concept = None
        value_str = str(value).strip().lower()
        for domain, concepts in DOMAINS.items():
            for c in concepts:
                synonyms = [s.lower() for s in get_synonyms(c)]
                if value_str == c.lower() or value_str in synonyms:
                    concept = c
                    return concept, domain
        return "Unknown", "Unknown"

    def infer_sheet_domain(self, sheet_name):
        # default heuristic: use user mapping if exists, else lowercase sheet name
        return self.sheet_domain_map.get(sheet_name, sheet_name.lower())

    # --- Build Metadata ---
    def build(self):
        for sheet_name in self.parser.get_sheet_names():
            sheet_df = self.parser.dataframes[sheet_name]
            ws = self.parser.sheets[sheet_name]
            sheet_domain = self.infer_sheet_domain(sheet_name)

            for cell, r_idx, c_idx in self.parser.iter_cells(sheet_name):
                coord = build_cell_coord(c_idx, r_idx)
                formula = self.extract_formula(cell)
                value = cell.value if not (formula and self.read_values_only) else cell.value
                data_type = detect_data_type(value)
                header_path = self.header_path_for(sheet_df, r_idx, c_idx)
                dependencies = self.extract_dependencies(formula) if formula else []
                semantic_region = self.detect_semantic_region(sheet_name, sheet_df, r_idx, c_idx, cell, formula)

                # Concept & domain
                concept, domain = self.detect_concept_domain(value)
                formula_semantic = get_formula(concept) if concept != "Unknown" else None

                # Compute formula result if numeric
                formula_result = None
                if formula:
                    try:
                        formula_result = compute_formula([{"cell": coord, "value": value}], formula)
                    except Exception:
                        formula_result = None

                # Optional embeddings for semantic search
                embedding = None
                if self.embed_fn:
                    embedding_text = " ".join([str(value)] + header_path + ([formula] if formula else []))
                    embedding = self.embed_fn(embedding_text)

                # Metadata dict
                meta = {
                    "sheet": sheet_name,
                    "cell": coord,
                    "row_idx": r_idx,
                    "col_idx": c_idx,
                    "value": value,
                    "formula": formula,
                    "formula_result": formula_result,
                    "header_path": header_path,
                    "data_type": data_type,
                    "dependencies": dependencies,
                    "semantic_region": semantic_region,
                    "sheet_domain": sheet_domain,
                    "concept": concept,
                    "domain": domain,
                    "formula_semantic": formula_semantic,
                    "cross_sheet": any("!" in d for d in dependencies),
                    "embedding": embedding
                }
                self.metadata.append(meta)
        return self.metadata
