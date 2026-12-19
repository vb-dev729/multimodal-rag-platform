from backend.app.services.conversation_service import ConversationService


class MemoryService:

    def __init__(
        self,
        max_messages=10,
        max_characters=8000
    ):

        self.conversation_service = ConversationService()

        self.max_messages = max_messages
        self.max_characters = max_characters

    def get_conversation_history(
        self,
        conversation_id,
        user_id
    ):

        # Verify conversation ownership
        conversation = self.conversation_service.get_conversation(
            conversation_id,
            user_id
        )

        if not conversation:
            raise ValueError("Conversation not found.")

        # Retrieve only this user's conversation messages
        messages = self.conversation_service.get_messages(
            conversation_id,
            user_id,
            limit=self.max_messages
        )

        history = [
            {
                "role": message["role"],
                "content": message["content"]
            }
            for message in messages
        ]

        # Limit total history size
        selected_history = []
        total_characters = 0

        for message in reversed(history):

            message_size = len(message["content"])

            if total_characters + message_size > self.max_characters:
                break

            selected_history.append(message)
            total_characters += message_size

        selected_history.reverse()

        return selected_history

    def format_history(self, conversation_history):

        if not conversation_history:
            return "No previous conversation."

        formatted_history = []

        for message in conversation_history:

            role = message["role"].capitalize()
            content = message["content"]

            formatted_history.append(
                f"{role}: {content}"
            )

        return "\n\n".join(formatted_history)