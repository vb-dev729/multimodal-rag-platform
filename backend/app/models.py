import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    DateTime,
    ForeignKey,
    Uuid
)

from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

from pgvector.sqlalchemy import Vector


# Base class for all database models
Base = declarative_base()


# Documents table
class Document(Base):

    __tablename__ = "documents"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    filename = Column(Text, nullable=False)

    total_pages = Column(Integer)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    # One document can contain multiple chunks
    chunks = relationship(
        "DocumentChunk",
        back_populates="document",
        cascade="all, delete-orphan"
    )


# Document chunks table
class DocumentChunk(Base):

    __tablename__ = "document_chunks"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    document_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False
    )

    chunk_id = Column(Text, nullable=False)

    page_number = Column(Integer, nullable=False)

    chunk_index = Column(Integer, nullable=False)

    text = Column(Text, nullable=False)

    character_count = Column(Integer)

    embedding = Column(Vector(384), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    document = relationship(
        "Document",
        back_populates="chunks"
    )