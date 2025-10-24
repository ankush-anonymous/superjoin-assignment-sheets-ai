from .embeddings import generate_query_embedding
from .tagging import context_aware_tag
from .aggregation import aggregate_cells
from .formula_parser import compute_formula
from .filters import filter_cells
from utils.similarity import cosine_similarity
from .ranker import Ranker
from src.semantic.synonym_handler import SynonymHandler
from src.semantic.concepts import TIME_PERIOD_SYNONYMS
import re

# --- Concept groups for semantic expansion ---
CONCEPT_GROUPS = {
    "profitability": ["GrossMargin", "NetMargin", "EBITDA", "Profit"],
    "budget_vs_actual": ["Budget", "Actual", "Target", "Planned"],
    "efficiency": ["Performance %", "ROI", "Utilization", "% to Target"]
}

# --- Initialize synonym handler ---
synonym_handler = SynonymHandler({
    "revenue": ["sales", "income", "turnover", "revenue"],
    "cost": ["expense", "spending", "outlay", "cost"],
    "profit": ["margin", "earnings", "gain", "profit"],
    "growth": ["increase", "rise", "improvement", "delta", "growth"],
    "customer": ["client", "buyer", "consumer"],
    "product": ["item", "goods", "merchandise", "product"],
    "budget": ["target", "planned", "forecast", "budget", "actual"],
    "lookup": ["vlookup", "index", "match", "xlookup", "search", "lookup formula"],
    "conditional": ["if", "sumif", "countif", "ifs", "conditional aggregation"],
    "time series": ["monthly", "quarterly", "yearly", "trend", "historical"],
    "benchmark": ["comparison", "industry standard", "ratio", "reference"],
    "efficiency": ["efficiency", "performance", "utilization", "productivity", "ROI", "return on investment"],
    "profitability": ["profitability", "gross margin", "net margin", "EBITDA", "profit"],
    "budget_vs_actual": ["budget", "actual", "target", "planned", "forecast", "variance"]
})

def detect_intent(query: str) -> str:
    q_lower = query.lower()
    if any(k in q_lower for k in ["total", "sum", "aggregate"]):
        return "total_metric"
    elif any(k in q_lower for k in ["average", "mean"]):
        return "average_metric"
    elif any(k in q_lower for k in ["growth", "increase", "delta", "change"]):
        return "growth_metric"
    elif any(k in q_lower for k in ["ratio", "percentage", "%"]):
        return "ratio_metric"
    elif any(k in q_lower for k in ["compare", "vs", "difference", "minus", "over"]):
        return "comparison_metric"
    elif "profitability" in q_lower:
        return "profitability_metric"
    elif "budget vs actual" in q_lower:
        return "comparison_metric"
    elif any(k in q_lower for k in ["efficiency", "performance", "roi"]):
        return "efficiency_metric"
    else:
        return "unknown"


def process_query(query: str, metadata: list, query_domain: str = None,
                  similarity_threshold=0.45, top_k=10, verbose=True):
    """
    Convert user query → semantic results with:
    - Synonym expansion
    - Concept group & time period mapping
    - Multi-formula computation
    - Automatic aggregation
    - Ranking with embedding + concept + numeric + formula context
    """

    # --- Expand query with synonyms ---
    expanded_terms = synonym_handler.expand_terms(query)
    q_lower = query.lower()

    # Add concept group terms
    for grp, concepts in CONCEPT_GROUPS.items():
        if grp in q_lower:
            expanded_terms += concepts

    # Map time periods
    for period, aliases in TIME_PERIOD_SYNONYMS.items():
        for alias in aliases:
            if alias.lower() in q_lower and period not in expanded_terms:
                expanded_terms.append(period)

    expanded_query = " ".join(expanded_terms)

    # --- Generate query embedding ---
    query_emb = generate_query_embedding(expanded_query)
    intent = detect_intent(expanded_query)
    matched_cells = []

    # --- Semantic Matching ---
    for cell in metadata:
        if "embedding" not in cell:
            continue
        sim = cosine_similarity(query_emb, cell["embedding"])
        if sim >= similarity_threshold:
            cell_copy = cell.copy()
            cell_copy["similarity"] = round(sim, 3)
            matched_cells.append(cell_copy)

    # --- Multi-formula detection ---
    formula_pattern = re.findall(
        r"([a-zA-Z\s]+)\s*(minus|plus|over|divided by|times)\s*([a-zA-Z\s]+)",
        expanded_query.lower()
    )

    for left, op, right in formula_pattern:
        left_cells = [c for c in matched_cells if any(
            term in str(c.get("concept", "")).lower() for term in synonym_handler.expand_terms(left.strip())
        )]
        right_cells = [c for c in matched_cells if any(
            term in str(c.get("concept", "")).lower() for term in synonym_handler.expand_terms(right.strip())
        )]

        if left_cells and right_cells:
            val = compute_formula(left_cells + right_cells, f"{left.strip()} {op} {right.strip()}")
            if val is not None:
                matched_cells.append({
                    "sheet": "Computed",
                    "cell": "-",
                    "value": round(val, 3),
                    "concept": f"Derived Metric ({left.strip()} {op} {right.strip()})",
                    "formula": f"{left.strip()} {op} {right.strip()}",
                    "similarity": 1.0,
                    "data_type": "number",
                    "formula_result": val,
                    "semantic_region": "computed"
                })

    # --- Intent-based aggregation ---
    if intent in ["total_metric", "average_metric"] and matched_cells:
        agg_method = "sum" if intent == "total_metric" else "average"
        total = aggregate_cells(matched_cells, method=agg_method)
        if total is not None:
            matched_cells.append({
                "sheet": "Aggregated",
                "cell": "-",
                "value": round(total, 3),
                "concept": "Aggregate",
                "formula": f"{agg_method.upper()} of matched cells",
                "similarity": 1.0,
                "data_type": "number",
                "formula_result": total,
                "semantic_region": "aggregated"
            })

    # --- Rank results ---
    ranker = Ranker(matched_cells)
    ranked_results = ranker.rank(query=expanded_query, query_domain=query_domain, top_k=top_k)

    # --- Verbose output ---
    if verbose:
        print(f"\nQuery Intent Detected: {intent}")
        if ranked_results:
            for res in ranked_results:
                print(f"Sheet: {res['sheet']}, Cell: {res['cell']}, "
                      f"Concept: {res.get('concept')}, Value: {res.get('value')}, "
                      f"Similarity: {res.get('similarity')}, Rank Score: {res.get('rank_score', 'N/A')}")
        else:
            print("⚠️ No semantic matches found.")

    return ranked_results, intent
