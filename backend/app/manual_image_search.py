import os
from uuid import UUID

from backend.app.embeddings.image_search import ImageSearch


def get_test_user_id() -> str:
    test_user_id = os.getenv("TEST_USER_ID")
    if not test_user_id or not test_user_id.strip():
        raise ValueError("TEST_USER_ID environment variable is required.")
    return str(UUID(test_user_id.strip()))


def main():
    user_id = get_test_user_id()

    print("\n========== IMAGE SEMANTIC SEARCH ==========")

    image_search = ImageSearch()

    query = "Find the diagram explaining computer system components."

    results = image_search.search_images(
        query=query,
        top_k=5,
        document_id="56d769d5-b604-4c47-807c-71c2beea698b",
        user_id=user_id
    )

    print("\nQuery:", query)
    print("\nRetrieved Images:", len(results))

    for index, image in enumerate(results, start=1):

        print(f"\n---------- Result {index} ----------")

        print("Filename:", image["filename"])
        print("Page:", image["page_number"])
        print("Similarity:", image["similarity_score"])
        print("Description:", image["description"])

    print("\n========== SEARCH COMPLETED ==========")


if __name__ == "__main__":
    main()
