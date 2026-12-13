from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda


def fake_llm(prompt_value):
    prompt = prompt_value.to_string()

    return "Simulated LLM Response:\n" + prompt


prompt_template = ChatPromptTemplate.from_template(
    """
    Answer the following question concisely.

    Question: {question}
    """
)

chain = prompt_template | RunnableLambda(fake_llm)

response = chain.invoke({
    "question": "What is an Arithmetic Logic Unit?"
})

print("LCEL Output:")
print(response)