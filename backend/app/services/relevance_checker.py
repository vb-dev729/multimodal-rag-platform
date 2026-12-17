class RelevanceChecker:

    def __init__(self, min_score=-5.0):
        self.min_score = min_score

    def filter_relevant(self, documents):

        relevant_documents = []

        for document in documents:

            score = document.get(
                "rerank_score",
                float("-inf")
            )

            if score >= self.min_score:
                relevant_documents.append(document)

        return relevant_documents