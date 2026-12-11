from backend.app.services.llm_service import LLMService


llm = LLMService()

prompt = """
You are a helpful AI assistant.

Explain what Retrieval Augmented Generation (RAG) is
in approximately 100 words.
"""

answer = llm.generate_answer(prompt)

print("\nGEMINI RESPONSE\n")
print(answer)