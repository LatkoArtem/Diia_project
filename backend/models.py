import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, JSON, ForeignKey, DateTime, Enum
from sqlalchemy.orm import relationship

from database import Base

def utcnow():
    return datetime.now(timezone.utc)

class SessionStatus(str, enum.Enum):
    draft = "draft"
    completed = "completed"

class ContractTemplate(Base):
    __tablename__ = "contract_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    code = Column(String, unique=True, index=True)  # назва файлу шаблону без .docx
    json_schema = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=utcnow)

class ContractSession(Base):
    __tablename__ = "contract_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    template_id = Column(Integer, ForeignKey("contract_templates.id"))
    answers = Column(JSON, default=dict)
    status = Column(Enum(SessionStatus), default=SessionStatus.draft)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    template = relationship("ContractTemplate")
