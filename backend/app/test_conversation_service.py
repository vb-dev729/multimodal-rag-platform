from backend.app.services.conversation_service import ConversationService


service = ConversationService()


# 1. Create conversation
conversation = service.create_conversation(
    title="ALU Discussion"
)

conversation_id = conversation["id"]

print("\nConversation Created:")
print(conversation)


# 2. Save user message
service.save_message(
    conversation_id=conversation_id,
    role="user",
    content="What is an ALU?"
)

print("\nUser message saved.")


# 3. Save assistant message
service.save_message(
    conversation_id=conversation_id,
    role="assistant",
    content="An ALU performs arithmetic and logical operations.",
    sources=[
        {
            "source": "Source 1",
            "document_name": "DSCA-PartA.pdf",
            "page_number": 7
        }
    ]
)

print("\nAssistant message saved.")


# 4. Retrieve conversation
retrieved = service.get_conversation(conversation_id)

print("\nRetrieved Conversation:")
print(retrieved)


# 5. Retrieve messages
messages = service.get_messages(conversation_id)

print("\nConversation History:")

for message in messages:
    print(message["role"], ":", message["content"])


print("\nConversation Service Test Completed!")