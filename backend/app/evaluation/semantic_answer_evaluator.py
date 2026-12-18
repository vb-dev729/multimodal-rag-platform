import json
import re

from backend.app.services.llm_service import LLMService


class SemanticAnswerEvaluator:

    def __init__(self):

        self.llm_service = LLMService()

    def evaluate(self, query, answer, required_points):

        if not required_points:

            return {
                "coverage": 0.0,
                "covered_points": [],
                "missing_points": [],
                "evaluations": [],
                "provider": None
            }

        numbered_points = "\n".join(
            f"{index}. {point}"
            for index, point in enumerate(required_points, start=1)
        )

        prompt = f"""
You are an expert evaluator of RAG-generated answers.

Your task is to evaluate whether the generated answer
semantically covers each required point.

USER QUESTION:
{query}

GENERATED ANSWER:
{answer}

REQUIRED POINTS:
{numbered_points}

EVALUATION RULES:

1. Evaluate every required point independently.
2. Mark a point as covered if the answer communicates
   its essential meaning, even using different wording.
3. Do not require exact phrase matching.
4. Do not give credit for vague or unrelated statements.
5. Do not assume information that is absent from the answer.
6. Be strict and objective.

Return ONLY valid JSON in this exact format:

{{
    "evaluations": [
        {{
            "point_number": 1,
            "covered": true,
            "reason": "Brief explanation"
        }}
    ]
}}

Include exactly one evaluation for every required point.
"""

        raw_response = self.llm_service.generate_answer(prompt)

        self.last_provider = self.llm_service.last_provider

        result = self._parse_json(raw_response)

        evaluations = result.get("evaluations", [])

        evaluation_map = {}

        for item in evaluations:

            try:

                point_number = int(item["point_number"])

                if 1 <= point_number <= len(required_points):

                    evaluation_map[point_number] = item

            except (KeyError, ValueError, TypeError):

                continue

        final_evaluations = []

        covered_points = []
        missing_points = []

        for index, point in enumerate(required_points, start=1):

            evaluation = evaluation_map.get(index, {})

            covered = evaluation.get("covered", False)

            # Only accept actual boolean values.
            if not isinstance(covered, bool):
                covered = False

            reason = evaluation.get(
                "reason",
                "No valid evaluation returned."
            )

            record = {
                "point_number": index,
                "required_point": point,
                "covered": covered,
                "reason": reason
            }

            final_evaluations.append(record)

            if covered:
                covered_points.append(point)
            else:
                missing_points.append(point)

        coverage = len(covered_points) / len(required_points)

        return {
            "coverage": round(coverage, 4),
            "covered_points": covered_points,
            "missing_points": missing_points,
            "evaluations": final_evaluations,
            "provider": self.last_provider
        }

    @staticmethod
    def _parse_json(response):

        response = response.strip()

        # Remove Markdown JSON fences if present.
        response = re.sub(
            r"^```(?:json)?\s*",
            "",
            response
        )

        response = re.sub(
            r"\s*```$",
            "",
            response
        )

        try:
            return json.loads(response)

        except json.JSONDecodeError:

            # Try extracting the JSON object.
            match = re.search(
                r"\{.*\}",
                response,
                re.DOTALL
            )

            if not match:
                raise ValueError(
                    "LLM returned invalid JSON."
                )

            return json.loads(match.group(0))