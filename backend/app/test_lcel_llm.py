from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from backend.app.services.llm_service import LLMService


llm_service = LLMService()


prompt_template = ChatPromptTemplate.from_template(
    """
You are a helpful AI assistant.

Answer the following question clearly and concisely.

Question:
{question}

Answer:
"""
)


def generate_response(prompt_value):
    prompt = prompt_value.to_string()

    return llm_service.generate_answer(prompt)


chain = prompt_template | RunnableLambda(generate_response)


response = chain.invoke({
    "question": "What is an Arithmetic Logic Unit?"
})


print("\nLCEL Generated Answer:")
print(response)

print("\nProvider Used:")
print(llm_service.last_provider)

print("\nLCEL with Existing LLM Service Test Passed!")