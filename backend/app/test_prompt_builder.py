from backend.app.services.prompt_builder import PromptBuilder


prompt_builder = PromptBuilder()

context = """
An Arithmetic Logic Unit (ALU) performs arithmetic
and logical operations.
"""

query = "What is an ALU?"

prompt = prompt_builder.build_prompt(
    query=query,
    context=context
)

print("Generated Prompt:")
print(prompt)

assert query in prompt
assert context.strip() in prompt
assert "[Source 1]" in prompt

print("\nLangChain PromptBuilder Test Passed!")