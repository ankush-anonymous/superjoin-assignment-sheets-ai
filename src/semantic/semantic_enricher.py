# src/parser/semantic_enricher.py

from typing import List, Dict, Any, Optional
import re
from collections import defaultdict

from semantic.concepts import get_domain, get_synonyms, get_formula, FORMULA_MAPPING
from semantic.formula_parser import compute_formula
from semantic.tagging import context_aware_tag, tag_concept

YEAR_RE = re.compile(r"\b(20\d{2})\b")
QUARTER_RE = re.compile(r"\bq([1-4])\b", re.I)
MONTH_RE = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", re.I)

class SemanticEnricher:
    """
    Enrich parsed cell metadata with:
      - formula_text: human friendly description of formula
      - concept: semantic concept (Revenue, Cost, Margin, etc.)
      - concept_family: domain + role (e.g., Revenue_Actual, Revenue_Budget)
      - sheet_domain: derived from sheet name or concepts
      - temporal_context: year/quarter/month when present in headers
      - concept_graph: mapping of concept families across sheets (built after enrich)
    """

    def __init__(self, cell_metadata: List[Dict[str, Any]], sheet_domain_map: Optional[Dict[str, str]] = None):
        self.cells = cell_metadata or []
        self.sheet_domain_map = sheet_domain_map or {}
        self.concept_graph: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    # -------------------------
    # --- Formula -> text -----
    # -------------------------
    def formula_to_text(self, formula: Optional[str]) -> str:
        if not formula:
            return ""
        f = formula.strip()
        # Known mapping first
        for concept, fmt in FORMULA_MAPPING.items():
            if concept.lower() in f.lower() or (fmt and any(tok.lower() in f.lower() for tok in re.findall(r"[A-Za-z]+", fmt))):
                return f"{concept}: derived metric ({f})"

        # heuristics for common formula types
        if re.search(r"\(.*revenue.*-.*cogs.*\).*/.*revenue", f, re.I) or re.search(r"revenue.*-.*cogs", f, re.I):
            return "Gross Profit Margin: (Revenue - COGS) / Revenue"
        if re.search(r"actual.*-.*target", f, re.I) or re.search(r"variance", f, re.I):
            return "Variance / Difference calculation"
        if re.search(r"\b(if|sumif|countif|sumifs|countifs)\b", f, re.I):
            return "Conditional aggregation (IF / SUMIF / COUNTIF)"
        if re.search(r"\b(vlookup|match|index)\b", f, re.I):
            return "Lookup formula (VLOOKUP / INDEX/MATCH)"
        if "%" in f:
            return "Percentage calculation"
        return f"Formula: {f}"

    # -------------------------
    # --- Temporal extraction -
    # -------------------------
    def extract_temporal_context(self, header_path: List[str]) -> Dict[str, Any]:
        ctx = {}
        header_text = " ".join(header_path).lower() if header_path else ""
        y = YEAR_RE.search(header_text)
        if y:
            ctx["year"] = int(y.group(1))
        q = QUARTER_RE.search(header_text)
        if q:
            ctx["quarter"] = f"Q{q.group(1)}"
        m = MONTH_RE.search(header_text)
        if m:
            mon = m.group(1).lower()
            mon_to_q = {"jan":"Q1","feb":"Q1","mar":"Q1","apr":"Q2","may":"Q2","jun":"Q2",
                        "jul":"Q3","aug":"Q3","sep":"Q3","oct":"Q4","nov":"Q4","dec":"Q4"}
            ctx["month"] = mon
            ctx["quarter"] = ctx.get("quarter", mon_to_q.get(mon))
        return ctx

    # -------------------------
    # --- Concept family ------
    # -------------------------
    def infer_concept_family(self, concept: str, header_path: List[str]) -> str:
        base = concept or "General"
        header_text = " ".join(header_path).lower() if header_path else ""
        if re.search(r"\b(target|budget)\b", header_text):
            suffix = "Budget" if "budget" in header_text else "Target"
            return f"{base}_{suffix}"
        if re.search(r"\b(actual|achieved|reported)\b", header_text):
            return f"{base}_Actual"
        if re.search(r"\b(forecast|project|estimate|proj)\b", header_text):
            return f"{base}_Forecast"
        if "%" in header_text or re.search(r"(rate|ratio|%|percent)", header_text):
            return f"{base}_Ratio"
        return f"{base}_General"

    # -------------------------
    # --- Sheet domain infer ---
    # -------------------------
    def infer_sheet_domain(self, sheet_name: str, header_path: List[str]) -> str:
        if sheet_name in self.sheet_domain_map:
            return self.sheet_domain_map[sheet_name]
        header_text = " ".join(header_path).lower() if header_path else ""
        if any(k in header_text for k in ["revenue", "profit", "cogs", "ebitda", "expense"]):
            return "Finance"
        if any(k in header_text for k in ["employee", "headcount", "salary", "attrition"]):
            return "HR"
        if any(k in sheet_name.lower() for k in ["sales", "orders", "opps"]):
            return "Sales"
        if any(k in sheet_name.lower() for k in ["inventory", "stock", "warehouse"]):
            return "Inventory"
        if any(k in header_text for k in ["click", "impression", "ctr", "conversion", "cac", "ltv"]):
            return "Marketing"
        return sheet_name

    # -------------------------
    # --- Enrich per cell -----
    # -------------------------
    def enrich_cell(self, cell: Dict[str, Any]) -> Dict[str, Any]:
        cell_copy = cell.copy()
        header_path = cell_copy.get("header_path") or []
        sheet_name = cell_copy.get("sheet", "sheet")

        # 1. formula_text
        formula = cell_copy.get("formula")
        cell_copy["formula_text"] = self.formula_to_text(formula)

        # 2. concept tagging using embedding-based context-aware tagging
        try:
            concept = context_aware_tag(cell_copy)
        except Exception:
            concept = "General"
        cell_copy["concept"] = concept

        # 3. concept_family
        cell_copy["concept_family"] = self.infer_concept_family(concept, header_path)

        # 4. sheet_domain
        cell_copy["sheet_domain"] = self.infer_sheet_domain(sheet_name, header_path)

        # 5. temporal context
        cell_copy["temporal_context"] = self.extract_temporal_context(header_path)

        # 6. attach synonyms
        cell_copy["concept_synonyms"] = get_synonyms(concept) or []

        # 7. optionally compute simple formula result if possible
        if formula and not cell_copy.get("formula_result"):
            simple_numeric_tokens = re.findall(r"[\d\.\-]+", formula)
            non_cell_refs = not re.search(r"[A-Za-z]{1,3}\d+", formula)
            if non_cell_refs and simple_numeric_tokens:
                try:
                    normalized = formula.lstrip("=").replace("^", "**")
                    val = compute_formula([cell_copy], normalized)
                    cell_copy["formula_result"] = val
                except Exception:
                    cell_copy["formula_result"] = None

        return cell_copy

    # -------------------------
    # --- Build concept graph -
    # -------------------------
    def build_concept_graph(self, enriched_cells: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        graph = defaultdict(list)
        for c in enriched_cells:
            family = c.get("concept_family", "General_General")
            graph[family].append({
                "sheet": c.get("sheet"),
                "cell": c.get("cell"),
                "value": c.get("value"),
                "concept": c.get("concept"),
                "formula": c.get("formula"),
                "formula_result": c.get("formula_result"),
                "temporal_context": c.get("temporal_context")
            })
        return dict(graph)

    # -------------------------
    # --- Main enrich flow ----
    # -------------------------
    def enrich(self) -> List[Dict[str, Any]]:
        enriched = []
        for cell in self.cells:
            try:
                enriched_cell = self.enrich_cell(cell)
                enriched.append(enriched_cell)
            except Exception:
                minimal = cell.copy()
                minimal.setdefault("concept", "General")
                minimal.setdefault("formula_text", minimal.get("formula") or "")
                minimal.setdefault("temporal_context", {})
                enriched.append(minimal)

        # build and attach concept graph
        self.concept_graph = self.build_concept_graph(enriched)
        for cell in enriched:
            cell["_concept_graph_summary"] = {k: len(v) for k, v in self.concept_graph.items()}

        return enriched
