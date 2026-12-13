from langchain_core.prompts import ChatPromptTemplate


class PromptBuilder:

    def __init__(self):

        self.prompt_template = ChatPromptTemplate.from_template(
            """
You are an AI document intelligence assistant.

Your task is to answer the user's question using ONLY
the information available in the provided document context.

STRICT RULES:

1. Do not use outside knowledge.
2. Do not invent facts.
3. If the answer is not available in the context,
   clearly state that the documents do not contain sufficient information.
4. Always cite the sources used in your answer.
5. Use citation formats such as [Source 1], [Source 2].
6. Give clear, concise and accurate answers.
7. Use conversation history only to understand the user's intent
   and references to previous messages.
8. Never treat previous assistant responses as factual evidence.
   Verify factual claims using the retrieved document context.

CONVERSATION HISTORY:
{history}

RETRIEVED DOCUMENT CONTEXT:
{context}

CURRENT USER QUESTION:
{query}

ANSWER:
"""
        )

    def build_prompt(
        self,
        query: str,
        context: str,
        history: str = "No previous conversation."
    ) -> str:

        formatted_prompt = self.prompt_template.format(
            query=query,
            context=context,
            history=history
        )

        return formatted_prompt.strip()