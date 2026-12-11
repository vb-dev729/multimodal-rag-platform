from backend.app.services.context_builder import ContextBuilder
from backend.app.services.prompt_builder import PromptBuilder


documents = [
    {
        "document_name": "DSCA-PartA.pdf",
        "page_number": 9,
        "text": "ALU performs arithmetic and logic operations."
    },
    {
        "document_name": "DSCA-PartA.pdf",
        "page_number": 8,
        "text": "CPU performs arithmetic and logic operations."
    }
]

query = "Which component performs mathematical calculations?"


# Build context
context_builder = ContextBuilder()
context = context_builder.build_context(documents)

print("\nGENERATED CONTEXT\n")
print(context)


# Build prompt
prompt_builder = PromptBuilder()
prompt = prompt_builder.build_prompt(query, context)

print("\nGENERATED PROMPT\n")
print(prompt)