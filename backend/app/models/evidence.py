from sqlalchemy import Column, Integer, String, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.database.session import Base
from backend.app.models.base import TimestampMixin


class EvidenceFile(Base, TimestampMixin):
    __tablename__ = "evidence_files"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(Integer, ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_hash = Column(String(64), nullable=True)  # SHA-256 for duplicate detection
    file_size_bytes = Column(Integer, nullable=True)
    mime_type = Column(String(100), default="image/jpeg", nullable=False)
    meta_info = Column(JSON, default=dict, nullable=True)

    return_request = relationship("ReturnRequest", back_populates="evidence_files")
    analysis = relationship("EvidenceAnalysis", back_populates="evidence_file", uselist=False, cascade="all, delete-orphan")
