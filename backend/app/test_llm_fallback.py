from backend.app.services.llm_service import LLMService


llm_service = LLMService()

prompt = """
Answer the following question briefly.

Question: What does the Arithmetic Logic Unit (ALU) do?
"""

try:

    answer = llm_service.generate_answer(prompt)

    print("\nGenerated Answer:")
    print(answer)

    print("\nProvider Used:")
    print(llm_service.last_provider)

except Exception as error:

    print("\nGeneration Failed:")
    print(error)