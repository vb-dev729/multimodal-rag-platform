import json
import logging
import re

from backend.app.services.llm_service import LLMService


logger = logging.getLogger(__name__)


class QueryDecomposer:

    def __init__(self, max_subqueries=3):

        self.llm_service = LLMService()
        self.max_subqueries = max_subqueries

    def decompose_query(self, query: str) -> list[str]:

        """
        Break a complex query into focused,
        independently searchable subqueries.

        Simple queries are returned unchanged.
        """

        query = query.strip()

        if not query:
            return [query]

        prompt = f"""
You are an expert query decomposition system
for a multimodal document retrieval platform.

Your task is to break complex questions into
specific, independently searchable subqueries.

IMPORTANT RULES:

1. Identify every distinct information requirement
   in the original question.

2. Generate a separate subquery for each
   distinct information requirement.

3. Each subquery must be specific and meaningful
   when searched independently.

4. Avoid vague questions such as:
   - What topics are discussed?
   - What philosophies are shown?
   - Explain the concepts.
   - What are their differences?

5. Use specific terminology from the original
   question and available conversation context.

6. Never invent concept names or introduce
   unrelated information.

7. COMPARISON RULE:

   When the question asks to compare multiple concepts:

   - Generate a subquery explaining the concepts.
   - Generate another subquery asking about their
     specific differences.
   - Explicitly mention the names of the concepts
     whenever those names are available.

   Never use generic references such as:
   "the philosophies shown in the document"
   when specific concept names are available.

8. If a question contains multiple independent
   information requirements, separate them.

9. Generate at most {self.max_subqueries} subqueries.

10. Simple questions should remain a single subquery.

11. Preserve the original meaning.

12. Do not answer the questions.

13. Return ONLY valid JSON.
    Do not include markdown or explanations.

EXAMPLE 1:

Original question:
Explain environmental justice and compare the
environmental philosophies shown in the document.

Expected output:

{{
    "subqueries": [
        "What is environmental justice and what are its fundamental principles?",
        "Explain anthropocentrism, biocentrism and ecocentrism.",
        "What are the differences between anthropocentrism, biocentrism and ecocentrism?"
    ]
}}

EXAMPLE 2:

Original question:
What is the role of the ALU?

Expected output:

{{
    "subqueries": [
        "What is the role of the ALU?"
    ]
}}

EXAMPLE 3:

Original question:
Explain the components of a computer system
and compare the functions of the ALU and control unit.

Expected output:

{{
    "subqueries": [
        "What are the main components of a computer system?",
        "What is the function of the ALU?",
        "What are the differences between the ALU and control unit?"
    ]
}}

EXAMPLE 4:

Original question:
What is environmental justice and what are its principles?

Expected output:

{{
    "subqueries": [
        "What is environmental justice?",
        "What are the fundamental principles of environmental justice?"
    ]
}}

Original question:

{query}
"""

        try:

            response = self.llm_service.generate_answer(prompt)

            if not response:
                logger.warning(
                    "Empty response from LLM. Using original query."
                )
                return [query]

            response = response.strip()

            # Remove markdown code fences if present.
            response = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                response,
                flags=re.IGNORECASE
            ).strip()

            # Parse JSON response.
            data = json.loads(response)

            if not isinstance(data, dict):
                raise ValueError(
                    "LLM response must be a JSON object."
                )

            subqueries = data.get("subqueries", [])

            if not isinstance(subqueries, list):
                raise ValueError(
                    "Subqueries must be a list."
                )

            cleaned_queries = []

            for item in subqueries:

                if not isinstance(item, str):
                    continue

                item = item.strip()

                # Remove empty and duplicate queries.
                if (
                    item
                    and item.lower() not in {
                        q.lower() for q in cleaned_queries
                    }
                ):
                    cleaned_queries.append(item)

            # Limit generated subqueries.
            cleaned_queries = cleaned_queries[
                :self.max_subqueries
            ]

            # Fallback if the LLM returns no valid queries.
            if not cleaned_queries:
                return [query]

            logger.info("Original query: %s", query)

            logger.info(
                "Generated subqueries: %s",
                cleaned_queries
            )

            return cleaned_queries

        except Exception:

            logger.exception(
                "Query decomposition failed. "
                "Using original query."
            )

            return [query]