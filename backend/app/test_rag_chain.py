from backend.app.services.prompt_builder import PromptBuilder
from backend.app.services.llm_service import LLMService
from backend.app.services.rag_chain import RAGAnswerChain


prompt_builder = PromptBuilder()
llm_service = LLMService()

rag_chain = RAGAnswerChain(
    prompt_builder=prompt_builder,
    llm_service=llm_service
)

query = "What is an ALU?"

context = """
An Arithmetic Logic Unit (ALU) is a functional unit
of a computer that performs arithmetic and logical operations.
"""

answer = rag_chain.invoke(
    query=query,
    context=context
)

print("\nRAG Chain Answer:")
print(answer)

print("\nProvider Used:")
print(llm_service.last_provider)

assert isinstance(answer, str)
assert len(answer.strip()) > 0

print("\nLCEL RAG Chain Test Passed!")