# src/semantic/ranker.py

from typing import List, Dict, Any
from difflib import SequenceMatcher
import numpy as np
import re
from .tagging import context_aware_tag
from .concepts import TIME_PERIOD_SYNONYMS, CONCEPT_SYNONYMS
from .embedding_utils import get_embedding, cosine_similarity

def text_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

class Ranker:
    def __init__(self, metadata: List[Dict[str, Any]]):
        self.metadata = metadata
        # Precompute embeddings and tags for each cell
        for cell in self.metadata:
            header_text = " ".join(cell.get("header_path", []))
            value_text = str(cell.get("value", ""))
            combined_text = header_text + " " + value_text
            cell["embedding"] = get_embedding(combined_text)
            cell["concept_tag"] = context_aware_tag(cell)
            # formula semantic if exists
            formula = cell.get("formula")
            if formula:
                cell["formula_semantic"] = formula.lower()
            else:
                cell["formula_semantic"] = None
            # optional: assign time period if header contains it
            cell["time_period"] = self.detect_time_period(cell)

    def detect_time_period(self, cell_meta: Dict[str, Any]) -> str:
        headers = [str(h).lower() for h in cell_meta.get("header_path", [])]
        for period, aliases in TIME_PERIOD_SYNONYMS.items():
            if any(alias.lower() in " ".join(headers) for alias in aliases):
                return period
        return ""

    def score_cell(self, cell_meta: Dict[str, Any], query: str, query_domain: str = None) -> float:
        score = 0.0
        q_lower = query.lower()

        # 1️⃣ Header similarity
        header_text = " ".join(cell_meta.get("header_path", []))
        score += 0.2 * text_similarity(header_text, query)

        # 2️⃣ Value similarity
        value = cell_meta.get("value")
        score += 0.1 * text_similarity(str(value), query) if isinstance(value, str) else 0.0

        # 3️⃣ Formula semantic match
        formula_sem = cell_meta.get("formula_semantic", "")
        score += 0.25 if formula_sem and any(term in formula_sem for term in q_lower.split()) else 0.0

        # 4️⃣ Functional formula match
        func_terms = ["percentage", "average", "conditional", "lookup"]
        func_score = 0.1 if any(term in q_lower and term == cell_meta.get("functional_tag") for term in func_terms) else 0.0
        score += func_score

        # 5️⃣ Comparative & benchmark match
        comp_terms = ["vs", "comparison", "trend", "benchmark", "time series"]
        score += 0.1 if any(term in q_lower for term in comp_terms) and cell_meta.get("comparison_tag") else 0.0

        # 6️⃣ Numeric match
        numeric_query = None
        try:
            numeric_query = float(re.findall(r"[\d.]+", query)[0])
        except IndexError:
            pass
        formula_result = cell_meta.get("formula_result")
        numeric_score = 0.0
        if numeric_query is not None and formula_result is not None and formula_result != 0:
            diff_ratio = abs(numeric_query - formula_result) / abs(formula_result)
            numeric_score = max(0, 1 - diff_ratio)
        elif numeric_query is None and formula_result is not None:
            numeric_score = 0.5
        score += 0.15 * numeric_score

        # 7️⃣ Domain match
        sheet_domain = cell_meta.get("sheet_domain", "")
        score += 0.05 if query_domain and sheet_domain and sheet_domain.lower() == query_domain.lower() else 0.0

        # 8️⃣ Embedding similarity
        query_emb = get_embedding(query)
        emb_sim = cosine_similarity(cell_meta.get("embedding"), query_emb)
        score += 0.15 * emb_sim

        # 9️⃣ Concept match using context-aware tagging
        cell_concept = cell_meta.get("concept_tag", "General")
        query_concept = context_aware_tag({"value": query, "header_path": []})
        score += 0.1 if cell_concept == query_concept else 0.0

        # 🔟 Concept group boost (profitability, budget vs actual)
        concept_groups = {
            "profitability": ["GrossMargin", "NetMargin", "EBITDA", "Profit"],
            "budget_vs_actual": ["Budget", "Actual", "Target", "Planned"]
        }
        for grp, concepts in concept_groups.items():
            if grp in q_lower and cell_concept in concepts:
                score += 0.1

        # 1️⃣1️⃣ Time period boost
        if any(alias.lower() in q_lower for aliases in TIME_PERIOD_SYNONYMS.values() for alias in aliases):
            if cell_meta.get("time_period") in TIME_PERIOD_SYNONYMS:
                score += 0.05

        return round(score, 3)

    def rank(self, query: str, query_domain: str = None, top_k: int = 10) -> List[Dict[str, Any]]:
        terms = query.split()
        scored = []

        for cell in self.metadata:
            term_scores = [self.score_cell(cell, term, query_domain) for term in terms]
            avg_score = np.mean(term_scores)
            if avg_score > 0:
                cell_copy = cell.copy()
                cell_copy["rank_score"] = round(avg_score, 3)
                scored.append((avg_score, cell_copy))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [cell for _, cell in scored[:top_k]]
