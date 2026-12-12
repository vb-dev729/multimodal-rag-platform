from backend.app.services.conversation_service import ConversationService
from backend.app.services.memory_service import MemoryService
from backend.app.services.query_rewriter import QueryRewriter


conversation_service = ConversationService()
memory_service = MemoryService()
query_rewriter = QueryRewriter()


# Create a conversation
conversation = conversation_service.create_conversation(
    title="ALU Query Rewriting Test"
)

conversation_id = conversation["id"]


# Save previous conversation
conversation_service.save_message(
    conversation_id,
    "user",
    "What is an ALU?"
)

conversation_service.save_message(
    conversation_id,
    "assistant",
    "An ALU is a component of the CPU that performs arithmetic and logical operations."
)

conversation_service.save_message(
    conversation_id,
    "user",
    "What are its main functions?"
)

conversation_service.save_message(
    conversation_id,
    "assistant",
    "Its main functions include arithmetic calculations and logical operations."
)


# Retrieve conversation history
history = memory_service.get_conversation_history(
    conversation_id
)


# Current follow-up question
current_query = "How does it differ from the control unit?"


print("\nOriginal Query:")
print(current_query)


# Rewrite query
rewritten_query = query_rewriter.rewrite_query(
    current_query,
    history
)


print("\nRewritten Query:")
print(rewritten_query)


print("\nLLM Provider:")
print(query_rewriter.llm_service.last_provider)


print("\nQuery Rewriting Test Completed!")