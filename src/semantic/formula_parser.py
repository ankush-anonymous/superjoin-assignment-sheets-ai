# src/semantic/formula_parser.py

import re
from .concepts import FORMULA_MAPPING, get_synonyms

# -------------------------
# --- Basic formula eval ---
# -------------------------
def compute_formula(cells, expression: str):
    """
    Compute a formula or expression from cells metadata.
    
    Supports:
    - concept names / synonyms
    - numeric values
    - cell references (A1, B2)
    - ranges (A1:A5)
    - basic Excel functions: SUM, AVERAGE, MIN, MAX, IF
    """
    concept_values = {}
    cell_refs = {}

    for c in cells:
        val = c.get("value")
        if val is None:
            continue
        try:
            val_float = float(str(val).replace(",", "").strip())
        except (ValueError, TypeError):
            continue

        # Concept mapping
        concept = c.get("concept", "").lower()
        concept_values[concept] = val_float
        for syn in get_synonyms(concept):
            concept_values[syn.lower()] = val_float

        # Cell reference mapping
        cell_ref = c.get("cell_ref")
        if cell_ref:
            cell_refs[cell_ref.upper()] = val_float

    expr = expression.upper()

    # Replace concept names / synonyms
    for concept, val in concept_values.items():
        expr = re.sub(rf"\b{re.escape(concept.upper())}\b", str(val), expr)

    # Replace cell references
    for ref, val in cell_refs.items():
        expr = re.sub(rf"\b{ref}\b", str(val), expr)

    # Handle ranges for SUM / AVERAGE / MIN / MAX
    range_pattern = r"([A-Z]+\d+):([A-Z]+\d+)"
    matches = re.findall(range_pattern, expr)
    for start, end in matches:
        values = []
        start_col, start_row = re.match(r"([A-Z]+)(\d+)", start).groups()
        end_col, end_row = re.match(r"([A-Z]+)(\d+)", end).groups()
        for col_ord in range(ord(start_col), ord(end_col)+1):
            for row in range(int(start_row), int(end_row)+1):
                key = f"{chr(col_ord)}{row}"
                if key in cell_refs:
                    values.append(cell_refs[key])
        expr = expr.replace(f"{start}:{end}", str(values))

    # Handle basic Excel functions
    expr = re.sub(r"SUM\((.*?)\)", r"sum(\1)", expr)
    expr = re.sub(r"AVERAGE\((.*?)\)", r"sum(\1)/len(\1)", expr)
    expr = re.sub(r"MIN\((.*?)\)", r"min(\1)", expr)
    expr = re.sub(r"MAX\((.*?)\)", r"max(\1)", expr)
    if_pattern = r"IF\(([^,]+),([^,]+),([^)]+)\)"
    expr = re.sub(if_pattern, r"(\2 if \1 else \3)", expr)

    # Replace arithmetic words
    expr = expr.replace("MINUS", "-").replace("PLUS", "+")
    expr = expr.replace("OVER", "/").replace("DIVIDED BY", "/").replace("TIMES", "*")
    expr = expr.replace("%", "*0.01")

    # Standard mapped formulas
    if expression in FORMULA_MAPPING:
        mapped_expr = FORMULA_MAPPING[expression]
        expr = mapped_expr.upper()
        for concept, val in concept_values.items():
            expr = re.sub(rf"\b{re.escape(concept.upper())}\b", str(val), expr)

    # Evaluate safely
    try:
        result = eval(expr)
        return result
    except Exception:
        return None

# -------------------------
# --- Formula semantics ---
# -------------------------
def formula_semantics(formula: str) -> str:
    """
    Map a formula string to a semantic metric name.
    Example:
        =(Revenue-COGS)/Revenue -> "Gross Profit Margin"
        =Actual-Target -> "Variance"
        IF(Sales>100,1,0) -> "Conditional"
    """
    f = formula.lower() if formula else ""
    if not f:
        return "Unknown"

    # Try direct mapping
    for concept, fmt in FORMULA_MAPPING.items():
        if concept.lower() in f or (fmt and any(tok.lower() in f for tok in re.findall(r"[A-Za-z]+", fmt))):
            return concept

    # Heuristic rules
    if re.search(r"\(.*revenue.*-.*cogs.*\).*/.*revenue", f) or re.search(r"revenue.*-.*cogs", f):
        return "Gross Profit Margin"
    if re.search(r"actual.*-.*target", f) or re.search(r"variance", f):
        return "Variance"
    if re.search(r"\b(if|sumif|countif|sumifs|countifs)\b", f):
        return "Conditional Aggregation"
    if re.search(r"\b(vlookup|match|index)\b", f):
        return "Lookup Formula"
    if "%" in f:
        return "Percentage Calculation"
    return "General Formula"

# -------------------------
# --- Enrich metadata -----
# -------------------------
def enrich_formula_results(metadata):
    """
    Iterate over metadata cells and compute formula_result + semantic.
    Adds 'formula_result' and 'formula_semantic' keys to each cell.
    """
    for cell in metadata:
        formula = cell.get("formula")
        if formula:
            result = compute_formula(metadata, formula)
            cell["formula_result"] = result
            cell["formula_semantic"] = formula_semantics(formula)
        else:
            cell["formula_result"] = None
            cell["formula_semantic"] = None
    return metadata


# --- Formula functional / comparative tagging ---
def detect_functional_tag(formula: str) -> str:
    f = formula.lower() if formula else ""
    if not f:
        return "other"
    if "%" in f or "/" in f:
        return "percentage"
    if any(fn in f for fn in ["average", "sum/count"]):
        return "average"
    if any(fn in f for fn in ["if", "sumif", "countif", "sumifs", "countifs"]):
        return "conditional"
    if any(fn in f for fn in ["vlookup", "index", "match", "xlookup"]):
        return "lookup"
    return "other"

def detect_comparative_tag(cell: dict) -> str:
    header_text = " ".join(cell.get("header_path", [])).lower()
    sheet_name = cell.get("sheet_name", "").lower()
    formula_text = str(cell.get("formula", "")).lower()

    if any(w in header_text+sheet_name for w in ["budget", "actual"]):
        return "budget_actual"
    if any(w in header_text+sheet_name for w in ["month", "quarter", "year"]):
        return "time_series"
    if any(w in formula_text for w in ["ratio", "benchmark", "vs"]):
        return "benchmark"
    return None

# --- Enrich metadata ---
def enrich_formula_results(metadata):
    for cell in metadata:
        formula = cell.get("formula")
        if formula:
            cell["formula_result"] = compute_formula(metadata, formula)
            cell["formula_semantic"] = formula_semantics(formula)
            cell["functional_tag"] = detect_functional_tag(formula)
            cell["comparison_tag"] = detect_comparative_tag(cell)
        else:
            cell["formula_result"] = None
            cell["formula_semantic"] = None
            cell["functional_tag"] = "other"
            cell["comparison_tag"] = None
    return metadata
