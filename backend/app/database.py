import os
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# Locate backend/.env
BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")

# Read database URL
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from backend/.env")

# Create SQLAlchemy engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


@contextmanager
def user_session(user_id):
    """
    Yield an ORM Session inside an explicit transaction with
    transaction-local `app.current_user_id` set for PostgreSQL RLS.
    """
    if not user_id:
        raise ValueError("user_id is required.")

    user_uuid = UUID(str(user_id))

    with Session(engine) as session:
        try:
            session.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": str(user_uuid)},
            )
            yield session
            if session.in_transaction():
                session.commit()
        except Exception:
            session.rollback()
            raise


@contextmanager
def user_connection(user_id):
    """
    Yield a Core Connection inside an explicit transaction with
    transaction-local `app.current_user_id` set for PostgreSQL RLS.
    """
    if not user_id:
        raise ValueError("user_id is required.")

    user_uuid = UUID(str(user_id))

    with engine.begin() as connection:
        connection.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_uuid)},
        )
        yield connection


def test_database_connection():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            print("Database connection successful!")
            print("Test result:", result.scalar())

    except Exception as error:
        print("Database connection failed!")
        print("Error:", error)


if __name__ == "__main__":
    test_database_connection()