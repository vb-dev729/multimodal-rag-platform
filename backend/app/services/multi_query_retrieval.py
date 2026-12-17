from collections import defaultdict


class MultiQueryRetrieval:

    def __init__(self, rrf_k=60):
        self.rrf_k = rrf_k

    def merge_ranked_results(self, ranked_lists):

        """
        Merge ranked results from multiple subqueries
        using Reciprocal Rank Fusion (RRF).
        """

        scores = defaultdict(float)
        documents = {}

        for results in ranked_lists:

            seen_in_list = set()

            for rank, document in enumerate(results, start=1):

                chunk_id = document.get("chunk_id")

                if not chunk_id:
                    continue

                # Avoid counting duplicate chunks
                # within the same ranked list.
                if chunk_id in seen_in_list:
                    continue

                seen_in_list.add(chunk_id)

                # RRF formula.
                scores[chunk_id] += (
                    1 / (self.rrf_k + rank)
                )

                documents[chunk_id] = document

        merged_results = []

        for chunk_id, score in scores.items():

            document = documents[chunk_id].copy()

            document["multi_query_rrf_score"] = score

            merged_results.append(document)

        # Sort by descending RRF score.
        merged_results.sort(
            key=lambda item: item["multi_query_rrf_score"],
            reverse=True
        )

        return merged_results