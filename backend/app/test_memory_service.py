from backend.app.services.conversation_service import ConversationService
from backend.app.services.memory_service import MemoryService


conversation_service = ConversationService()
memory_service = MemoryService()


# Create a test conversation
conversation = conversation_service.create_conversation(
    title="Memory Service Test"
)

conversation_id = conversation["id"]

print("\nConversation ID:")
print(conversation_id)


# Save conversation messages
conversation_service.save_message(
    conversation_id,
    "user",
    "What is an ALU?"
)

conversation_service.save_message(
    conversation_id,
    "assistant",
    "An ALU performs arithmetic and logical operations."
)

conversation_service.save_message(
    conversation_id,
    "user",
    "What are its main functions?"
)

conversation_service.save_message(
    conversation_id,
    "assistant",
    "It performs arithmetic calculations and logical comparisons."
)


# Retrieve conversation history
history = memory_service.get_conversation_history(
    conversation_id
)

print("\nRetrieved Conversation History:")

for message in history:
    print(message)


# Format conversation history
formatted_history = memory_service.format_history(history)

print("\nFormatted Conversation History:")
print(formatted_history)


print("\nMemory Service Test Completed!")