from sqlalchemy import text
from backend.app.database import engine


class ConversationService:

    def create_conversation(self, title="New Conversation"):

        query = text("""
            INSERT INTO conversations (title)
            VALUES (:title)
            RETURNING id, title, created_at, updated_at
        """)

        with engine.begin() as connection:
            result = connection.execute(
                query,
                {"title": title}
            )

            conversation = result.mappings().one()

        return dict(conversation)


    def get_conversation(self, conversation_id):

        query = text("""
            SELECT id, title, created_at, updated_at
            FROM conversations
            WHERE id = :conversation_id
        """)

        with engine.connect() as connection:
            result = connection.execute(
                query,
                {"conversation_id": conversation_id}
            )

            conversation = result.mappings().first()

        return dict(conversation) if conversation else None


    def update_conversation(self, conversation_id):

        query = text("""
            UPDATE conversations
            SET updated_at = NOW()
            WHERE id = :conversation_id
        """)

        with engine.begin() as connection:
            connection.execute(
                query,
                {"conversation_id": conversation_id}
            )


    def save_message(
        self,
        conversation_id,
        role,
        content,
        sources=None
    ):

        query = text("""
            INSERT INTO messages (
                conversation_id,
                role,
                content,
                sources
            )
            VALUES (
                :conversation_id,
                :role,
                :content,
                CAST(:sources AS JSONB)
            )
            RETURNING id, conversation_id, role, content, sources, created_at
        """)

        import json

        with engine.begin() as connection:
            result = connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "role": role,
                    "content": content,
                    "sources": json.dumps(sources or [])
                }
            )

            message = result.mappings().one()

        self.update_conversation(conversation_id)

        return dict(message)


    def get_messages(self, conversation_id, limit=20):

        query = text("""
            SELECT id, conversation_id, role, content, sources, created_at
            FROM messages
            WHERE conversation_id = :conversation_id
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)

        with engine.connect() as connection:
            result = connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "limit": limit
                }
            )

            messages = [
                dict(row)
                for row in result.mappings().all()
            ]

        return list(reversed(messages))