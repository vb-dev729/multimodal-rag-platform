from backend.app.services.llm_service import LLMService


class QueryRewriter:

    def __init__(self):

        self.llm_service = LLMService()

    def rewrite_query(self, current_query, conversation_history):

        if not current_query or not current_query.strip():
            raise ValueError("Query cannot be empty.")

        # No history means no rewriting is necessary
        if not conversation_history:
            return current_query.strip()

        history_text = "\n\n".join(
            [
                f"{message['role'].capitalize()}: {message['content']}"
                for message in conversation_history
            ]
        )

        prompt = f"""
You are a conversational query rewriting assistant.

Your task is to rewrite the user's current question into a
self-contained search query using the previous conversation.

RULES:

1. Resolve references such as it, its, they, them and those
   using the conversation history.

2. Preserve the original meaning and intent of the question.

3. Do not answer the question.

4. Do not introduce information that is not supported
   by the conversation.

5. If the current question is already self-contained,
   return it unchanged.

6. Return ONLY the rewritten query.
   Do not include explanations, labels or quotation marks.

PREVIOUS CONVERSATION:

<conversation_history>
{history_text}
</conversation_history>

CURRENT QUESTION:

<current_question>
{current_query}
</current_question>

REWRITTEN QUERY:
"""

        try:

            rewritten_query = self.llm_service.generate_answer(prompt)

            rewritten_query = rewritten_query.strip()

            # Remove accidental surrounding quotation marks
            rewritten_query = rewritten_query.strip('"').strip("'")

            if not rewritten_query:
                return current_query.strip()

            return rewritten_query

        except Exception as error:

            print("Query rewriting failed:", error)

            # Fall back to the original query
            return current_query.strip()