import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    BigInteger,
    DateTime,
    ForeignKey,
    Uuid,
    UniqueConstraint
)

from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

from pgvector.sqlalchemy import Vector


# ==========================================
# Base class for all database models
# ==========================================

Base = declarative_base()


# ==========================================
# Documents table
# ==========================================

class Document(Base):

    __tablename__ = "documents"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    # Supabase authenticated user's UUID
    user_id = Column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True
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

    # One document can contain multiple images
    images = relationship(
        "DocumentImage",
        back_populates="document",
        cascade="all, delete-orphan"
    )


# ==========================================
# Document chunks table
# ==========================================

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

    # Relationship with Document
    document = relationship(
        "Document",
        back_populates="chunks"
    )


# ==========================================
# Document images table
# ==========================================

class DocumentImage(Base):

    __tablename__ = "document_images"

    # Prevent duplicate images within the same document
    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "image_filename",
            name="uq_document_image"
        ),
    )

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    image_id = Column(
        Text,
        unique=True,
        nullable=False
    )

    document_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True
    )

    document_name = Column(Text, nullable=False)

    page_number = Column(Integer, nullable=False)

    image_filename = Column(Text, nullable=False)

    # Supabase Storage object key (<user_uuid>/<document_uuid>/<unique_filename>)
    # or legacy local filesystem path for older records
    image_path = Column(Text)

    image_index = Column(Integer)

    width = Column(Integer)

    height = Column(Integer)

    format = Column(String)

    size_bytes = Column(BigInteger)

    description = Column(Text, nullable=False)

    embedding = Column(Vector(384))

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    # Relationship with Document
    document = relationship(
        "Document",
        back_populates="images"
    )