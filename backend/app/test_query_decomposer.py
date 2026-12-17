from backend.app.services.query_decomposer import QueryDecomposer


def main():

    decomposer = QueryDecomposer()

    query = (
        "Explain environmental justice and compare "
        "the environmental philosophies shown "
        "in the document."
    )

    subqueries = decomposer.decompose_query(
        query
    )

    print("\nOriginal Query:")
    print(query)

    print("\nGenerated Subqueries:")

    for index, subquery in enumerate(
        subqueries,
        start=1
    ):

        print(f"{index}. {subquery}")

    print("\nTotal Subqueries:")
    print(len(subqueries))


if __name__ == "__main__":

    main()