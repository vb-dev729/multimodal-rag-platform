from typing import List, Dict


class RelevanceChecker:

    def __init__(self, min_score: float = -2.0):
        self.min_score = min_score

    def is_relevant(self, documents: List[Dict]) -> bool:

        if not documents:
            return False

        best_score = max(
            document["rerank_score"]
            for document in documents
        )

        return best_score >= self.min_score