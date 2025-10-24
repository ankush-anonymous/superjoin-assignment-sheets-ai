# src/semantic/tagging.py

from .concepts import DOMAINS, CONCEPT_SYNONYMS, TIME_PERIOD_SYNONYMS
from .embedding_utils import get_embedding, cosine_similarity

# Precompute embeddings for all concepts + synonyms
CONCEPT_EMBEDDINGS = {}
for concept, synonyms in CONCEPT_SYNONYMS.items():
    texts = [concept] + synonyms
    embeddings = [get_embedding(text) for text in texts]
    CONCEPT_EMBEDDINGS[concept] = sum(embeddings) / len(embeddings)

def embedding_tag_concept(cell_meta: dict, threshold: float = 0.6) -> str:
    """Assign a concept using embeddings of header + value + formula."""
    text_candidates = [str(cell_meta.get("value", ""))] + cell_meta.get("header_path", [])
    formula_text = cell_meta.get("formula_text", "")
    text_candidates.append(formula_text)
    cell_text = " ".join(text_candidates)
    cell_emb = get_embedding(cell_text)

    best_concept = "General"
    best_score = 0.0
    for concept, concept_emb in CONCEPT_EMBEDDINGS.items():
        sim = cosine_similarity(cell_emb, concept_emb)
        if sim > best_score:
            best_score = sim
            best_concept = concept
    return best_concept if best_score >= threshold else "General"

def tag_concept(cell_meta: dict) -> str:
    """Try embedding first, fallback to string match."""
    concept = embedding_tag_concept(cell_meta)
    if concept != "General":
        return concept

    # String match with domains
    text_candidates = [str(cell_meta.get("value", ""))] + cell_meta.get("header_path", [])
    formula_text = cell_meta.get("formula_text", "")
    text_candidates.append(formula_text)

    for domain, concepts in DOMAINS.items():
        for c in concepts:
            if any(c.lower() in str(tc).lower() for tc in text_candidates):
                return c

    # Synonym match
    for concept, synonyms in CONCEPT_SYNONYMS.items():
        for syn in synonyms:
            if any(syn.lower() in str(tc).lower() for tc in text_candidates):
                return concept

    # Marketing Spend vs ROI context
    value = str(cell_meta.get("value", "")).lower()
    headers = [str(h).lower() for h in cell_meta.get("header_path", [])]
    if "marketing spend" in " ".join(headers):
        return "MarketingSpend"
    if "marketing roi" in " ".join(headers) or "%" in value:
        return "MarketingROI"

    return "General"

def context_aware_tag(cell_meta: dict) -> str:
    """Use sheet name, headers, or value to refine tagging."""
    concept = tag_concept(cell_meta)
    value = str(cell_meta.get("value", ""))
    header_path = [str(h).lower() for h in cell_meta.get("header_path", [])]

    # Example heuristic: % in value + "target" → Efficiency
    if "%" in value and any("target" in h for h in header_path):
        return "Efficiency"

    return concept
