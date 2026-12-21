
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class LegalDocument(Base):
    __tablename__ = "legal_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    short_title: Mapped[str | None] = mapped_column(String(250))

    document_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    # Examples: act, rules, amendment, corrigendum, notification

    jurisdiction: Mapped[str] = mapped_column(
        String(100), default="India", nullable=False
    )

    issuing_authority: Mapped[str | None] = mapped_column(String(250))

    source_url: Mapped[str | None] = mapped_column(Text)
    source_filename: Mapped[str | None] = mapped_column(String(500))

    publication_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effective_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    version: Mapped[str | None] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(50), default="English")

    file_hash: Mapped[str | None] = mapped_column(String(128), index=True)

    is_official_source: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    source_metadata: Mapped[dict | None] = mapped_column(JSON)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    sections: Mapped[list["LegalSection"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


class LegalSection(Base):
    __tablename__ = "legal_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    document_id: Mapped[int] = mapped_column(
        ForeignKey("legal_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("legal_sections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Keep identifiers as strings: 43A, 66A, 6(9), Rule 3(1)(b).
    section_number: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    node_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="section"
    )
    # Examples: chapter, section, rule, subsection, clause, schedule

    title: Mapped[str | None] = mapped_column(String(1000))
    full_text: Mapped[str] = mapped_column(Text, nullable=False)

    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)

    source_locator: Mapped[str | None] = mapped_column(String(500))

    display_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    document: Mapped["LegalDocument"] = relationship(
        back_populates="sections"
    )

    parent: Mapped["LegalSection | None"] = relationship(
        back_populates="children",
        remote_side="LegalSection.id",
    )

    children: Mapped[list["LegalSection"]] = relationship(
        back_populates="parent",
        cascade="all, delete-orphan",
    )

    chunks: Mapped[list["LegalChunk"]] = relationship(
        back_populates="section",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "section_number",
            "node_type",
            name="uq_document_section_node",
        ),
    )


class LegalChunk(Base):
    __tablename__ = "legal_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    section_id: Mapped[int] = mapped_column(
        ForeignKey("legal_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)

    content: Mapped[str] = mapped_column(Text, nullable=False)

    token_count: Mapped[int | None] = mapped_column(Integer)

    # Reserved for future embedding-based retrieval.
    embedding_model: Mapped[str | None] = mapped_column(String(150))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    section: Mapped["LegalSection"] = relationship(
        back_populates="chunks"
    )

    __table_args__ = (
        UniqueConstraint(
            "section_id",
            "chunk_index",
            name="uq_section_chunk_index",
        ),
    )

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ResearchThread(Base):
    __tablename__ = "research_threads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class ResearchMessage(Base):
    __tablename__ = "research_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread_id: Mapped[int] = mapped_column(
        ForeignKey("research_threads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ResearchPin(Base):
    __tablename__ = "research_pins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread_id: Mapped[int] = mapped_column(
        ForeignKey("research_threads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("research_messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    pin_type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("legal_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_section_id: Mapped[int | None] = mapped_column(
        ForeignKey("legal_sections.id", ondelete="SET NULL"),
        nullable=True,
    )
    citation_data: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
