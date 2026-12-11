class PromptBuilder:

    def build_prompt(self, query: str, context: str) -> str:

        prompt = f"""
You are an AI document intelligence assistant.

Answer the user's question using ONLY the provided context.

STRICT RULES:

1. Do not use outside knowledge.
2. Do not invent facts.
3. If the answer is not present in the context,
   clearly state that the provided documents do not contain
   sufficient information.
4. Cite the sources used in your answer.
5. Use citations in the format [Source 1], [Source 2].
6. Provide a clear and concise answer.

CONTEXT:

{context}


USER QUESTION:

{query}


ANSWER:
"""

        return prompt.strip()