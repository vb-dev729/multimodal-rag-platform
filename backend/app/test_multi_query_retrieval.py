from backend.app.services.multi_query_retrieval import (
    MultiQueryRetrieval
)


def main():

    retrieval = MultiQueryRetrieval()

    ranked_lists = [

        [
            {"chunk_id": "A", "text": "Chunk A"},
            {"chunk_id": "B", "text": "Chunk B"},
            {"chunk_id": "C", "text": "Chunk C"}
        ],

        [
            {"chunk_id": "B", "text": "Chunk B"},
            {"chunk_id": "D", "text": "Chunk D"},
            {"chunk_id": "A", "text": "Chunk A"}
        ],

        [
            {"chunk_id": "D", "text": "Chunk D"},
            {"chunk_id": "A", "text": "Chunk A"},
            {"chunk_id": "E", "text": "Chunk E"}
        ]
    ]

    results = retrieval.merge_ranked_results(
        ranked_lists
    )

    print("\nMerged Results:\n")

    for result in results:

        print(
            f"Chunk: {result['chunk_id']} | "
            f"RRF Score: "
            f"{result['multi_query_rrf_score']:.6f}"
        )


if __name__ == "__main__":
    main()