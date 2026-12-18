from backend.app.services.llm_service import LLMService
from backend.app.services.citation_grounding_checker import (
    CitationGroundingChecker
)


def main():
    llm_service = LLMService()

    checker = CitationGroundingChecker(
        llm_service=llm_service
    )

    context = """
    [Source 1]
    Environmental justice seeks fair treatment and meaningful
    involvement of all people in environmental decisions.

    [Source 2]
    Anthropocentrism places human beings at the center of
    environmental concern.
    """

    answer = """
    Environmental justice seeks fair treatment and meaningful
    involvement of all people in environmental decisions. [Source 1]

    Anthropocentrism places humans at the center of environmental
    concern. [Source 2]
    """

    print("\nRunning Citation Grounding Check...\n")

    result = checker.verify(
        answer=answer,
        context=context
    )

    print("Overall Status:", result["overall_status"])
    print("Total Claims:", result["total_claims"])
    print("Supported Claims:", result["supported_claims"])
    print(
        "Partially Supported Claims:",
        result["partially_supported_claims"]
    )
    print("Unsupported Claims:", result["unsupported_claims"])

    print("\nIndividual Claim Verification:\n")

    for index, claim in enumerate(
        result["claim_verifications"],
        start=1
    ):
        print(f"Claim {index}: {claim['claim']}")
        print("Citations:", claim["citations"])
        print("Status:", claim["status"])
        print("Reason:", claim["reason"])
        print("-" * 60)


if __name__ == "__main__":
    main()