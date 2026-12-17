"""
Модели базы данных (Flask-SQLAlchemy).
Все связи — по внутренним ID (PK/FK).
Даты документов — Date (YYYY-MM-DD).
Временные метки событий — DateTime с timezone.
Суммы в фактах хранятся как строки, но при парсинге/расчётах — Decimal.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, Date, DateTime, Boolean,
    ForeignKey, Enum, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship

from app.database import db


class DocumentStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    ANALYZED = "analyzed"
    ERROR = "error"


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    HAS_WARNINGS = "has_warnings"
    ERROR = "error"


class Document(db.Model):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=False)
    internal_filename = Column(String(255), nullable=False, unique=True)
    extracted_text = Column(Text, nullable=False)
    doc_date = Column(Date, nullable=True)
    status = Column(Enum(DocumentStatus), nullable=False, default=DocumentStatus.UPLOADED)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    results = relationship(
        "Result",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="Result.created_at.desc()"
    )

    __table_args__ = (
        CheckConstraint("length(extracted_text) <= 20000", name="chk_text_length"),
    )

    def __repr__(self):
        return f"<Document id={self.id} title={self.title!r}>"


class Result(db.Model):
    __tablename__ = "results"

    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    provider = Column(String(100), nullable=False)
    prompt_version = Column(String(50), nullable=False)
    summary = Column(Text, nullable=True)
    doc_type = Column(String(100), nullable=True)
    raw_facts_json = Column(Text, nullable=True)
    warnings = Column(Text, nullable=True)
    verification_status = Column(Enum(VerificationStatus), nullable=False, default=VerificationStatus.PENDING)
    is_demo = Column(Boolean, nullable=False, default=False)
    parse_error = Column(Text, nullable=True)

    document = relationship("Document", back_populates="results")
    facts = relationship(
        "Fact",
        back_populates="result",
        cascade="all, delete-orphan",
        order_by="Fact.id"
    )

    def __repr__(self):
        return f"<Result id={self.id} doc_id={self.document_id} status={self.verification_status}>"


class Fact(db.Model):
    __tablename__ = "facts"

    id = Column(Integer, primary_key=True)
    result_id = Column(Integer, ForeignKey("results.id", ondelete="CASCADE"), nullable=False)
    field_name = Column(String(100), nullable=False)
    value = Column(Text, nullable=True)
    quote = Column(Text, nullable=True)
    page = Column(Integer, nullable=True)
    is_verified = Column(Boolean, nullable=False, default=False)
    is_edited = Column(Boolean, nullable=False, default=False)

    result = relationship("Result", back_populates="facts")

    __table_args__ = (
        UniqueConstraint("result_id", "field_name", name="uq_fact_per_result"),
    )

    def __repr__(self):
        return f"<Fact {self.field_name}={self.value!r} verified={self.is_verified}>"
