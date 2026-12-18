import json
import re


class CitationGroundingChecker:

    def __init__(self, llm_service):

        self.llm_service = llm_service

    def verify(self, answer: str, context: str):

        if not answer or not answer.strip():
            raise ValueError("Answer cannot be empty.")

        if not context or not context.strip():
            raise ValueError("Context cannot be empty.")

        prompt = f"""
You are a strict citation and evidence verification system.

Your task is to verify whether the citations in an AI-generated
answer are supported by the provided document context.

ANSWER:
{answer}

DOCUMENT CONTEXT:
{context}

INSTRUCTIONS:

1. Identify factual claims in the answer.
2. Identify the source citations attached to each claim.
3. Check whether the cited source actually supports the claim.
4. Do not assume that a citation is correct just because
   its source exists.
5. If the evidence partially supports a claim, mark it as partial.
6. If the evidence does not support the claim, mark it unsupported.
7. Do not use outside knowledge.
8. Ignore headings and purely stylistic statements.

Return ONLY valid JSON using this exact structure:

{{
    "overall_status": "supported | partially_supported | unsupported",
    "total_claims": 0,
    "supported_claims": 0,
    "partially_supported_claims": 0,
    "unsupported_claims": 0,
    "claim_verifications": [
        {{
            "claim": "Factual claim from the answer",
            "citations": ["Source 1"],
            "status": "supported | partially_supported | unsupported",
            "reason": "Explanation based on the document evidence"
        }}
    ]
}}
"""

        response = self.llm_service.generate_answer(prompt)

        # Remove Markdown JSON fences if returned by the LLM.

        response = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            response.strip(),
            flags=re.IGNORECASE
        )

        try:

            result = json.loads(response)

        except json.JSONDecodeError:

            raise ValueError(
                "Citation grounding checker returned invalid JSON."
            )

        # Validate the response structure.

        required_fields = [
            "overall_status",
            "total_claims",
            "supported_claims",
            "partially_supported_claims",
            "unsupported_claims",
            "claim_verifications"
        ]

        for field in required_fields:

            if field not in result:
                raise ValueError(
                    f"Missing field in grounding response: {field}"
                )

        if not isinstance(result["claim_verifications"], list):
            raise ValueError(
                "claim_verifications must be a list."
            )

        return result