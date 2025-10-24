# src/semantic/synonym_handler.py
from typing import List, Dict

class SynonymHandler:
    def __init__(self, synonyms_map: Dict[str, List[str]] = None):
        """
        synonyms_map: optional dictionary mapping a canonical term -> list of synonyms
        Example:
            {
                "revenue": ["income", "sales", "turnover"],
                "cost": ["expense", "spending"]
            }
        """
        self.synonyms_map = synonyms_map or {}

    def expand_terms(self, query: str) -> List[str]:
        """
        Return a list of query terms expanded with synonyms.
        """
        terms = query.lower().split()
        expanded = set(terms)

        for term in terms:
            for key, syns in self.synonyms_map.items():
                if term == key or term in syns:
                    expanded.add(key)
                    expanded.update(syns)

        return list(expanded)
