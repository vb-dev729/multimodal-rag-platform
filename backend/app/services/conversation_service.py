import json
from uuid import UUID

from sqlalchemy import text

from backend.app.database import user_connection


class ConversationService:

    def create_conversation(
        self,
        user_id,
        title="New Conversation"
    ):

        query = text("""
            INSERT INTO conversations (
                title,
                user_id
            )
            VALUES (
                :title,
                :user_id
            )
            RETURNING id, title, user_id, created_at, updated_at
        """)

        with user_connection(user_id) as connection:

            result = connection.execute(
                query,
                {
                    "title": title,
                    "user_id": UUID(str(user_id))
                }
            )

            conversation = result.mappings().one()

        return dict(conversation)

    def get_conversation(
        self,
        conversation_id,
        user_id
    ):

        query = text("""
            SELECT id, title, user_id, created_at, updated_at
            FROM conversations
            WHERE id = :conversation_id
              AND user_id = :user_id
        """)

        with user_connection(user_id) as connection:

            result = connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "user_id": UUID(str(user_id))
                }
            )

            conversation = result.mappings().first()

        return dict(conversation) if conversation else None

    def update_conversation(
        self,
        conversation_id,
        user_id
    ):

        query = text("""
            UPDATE conversations
            SET updated_at = NOW()
            WHERE id = :conversation_id
              AND user_id = :user_id
        """)

        with user_connection(user_id) as connection:

            connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "user_id": UUID(str(user_id))
                }
            )

    def save_message(
        self,
        conversation_id,
        user_id,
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
            SELECT
                id,
                :role,
                :content,
                CAST(:sources AS JSONB)
            FROM conversations
            WHERE id = :conversation_id
              AND user_id = :user_id
            RETURNING
                id,
                conversation_id,
                role,
                content,
                sources,
                created_at
        """)

        with user_connection(user_id) as connection:

            result = connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "user_id": UUID(str(user_id)),
                    "role": role,
                    "content": content,
                    "sources": json.dumps(sources or [])
                }
            )

            message = result.mappings().first()

            if not message:
                raise ValueError("Conversation not found.")

            connection.execute(
                text("""
                    UPDATE conversations
                    SET updated_at = NOW()
                    WHERE id = :conversation_id
                      AND user_id = :user_id
                """),
                {
                    "conversation_id": conversation_id,
                    "user_id": UUID(str(user_id))
                }
            )

        return dict(message)

    def get_messages(
        self,
        conversation_id,
        user_id,
        limit=20
    ):

        query = text("""
            SELECT
                m.id,
                m.conversation_id,
                m.role,
                m.content,
                m.sources,
                m.created_at
            FROM messages m
            INNER JOIN conversations c
                ON m.conversation_id = c.id
            WHERE c.id = :conversation_id
              AND c.user_id = :user_id
            ORDER BY m.created_at DESC, m.id DESC
            LIMIT :limit
        """)

        with user_connection(user_id) as connection:

            result = connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "user_id": UUID(str(user_id)),
                    "limit": limit
                }
            )

            messages = [
                dict(row)
                for row in result.mappings().all()
            ]

        return list(reversed(messages))

    def list_conversations(
        self,
        user_id,
        limit=50
    ):

        query = text("""
            SELECT
                c.id AS conversation_id,
                c.title,
                c.created_at,
                c.updated_at,
                COUNT(m.id)::int AS message_count,
                (
                    SELECT m2.content
                    FROM messages m2
                    WHERE m2.conversation_id = c.id
                      AND m2.role = 'user'
                    ORDER BY m2.created_at ASC, m2.id ASC
                    LIMIT 1
                ) AS first_message
            FROM conversations c
            LEFT JOIN messages m
                ON m.conversation_id = c.id
            WHERE c.user_id = :user_id
            GROUP BY c.id, c.title, c.created_at, c.updated_at
            ORDER BY COALESCE(c.updated_at, c.created_at) DESC
            LIMIT :limit
        """)

        with user_connection(user_id) as connection:

            result = connection.execute(
                query,
                {
                    "user_id": UUID(str(user_id)),
                    "limit": limit
                }
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    def delete_conversation(
        self,
        conversation_id,
        user_id
    ):

        query = text("""
            DELETE FROM conversations
            WHERE id = :conversation_id
              AND user_id = :user_id
            RETURNING id
        """)

        with user_connection(user_id) as connection:

            result = connection.execute(
                query,
                {
                    "conversation_id": conversation_id,
                    "user_id": UUID(str(user_id))
                }
            )

            deleted = result.mappings().first()

        return deleted is not None