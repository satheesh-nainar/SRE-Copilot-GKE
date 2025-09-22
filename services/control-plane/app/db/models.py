
from sqlalchemy import Column, String, JSON, DateTime, Boolean, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
from app.db.db import Base

class Finding(Base):
    __tablename__ = "findings"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind = Column(String(64), nullable=False)  # e.g., api-change, perf, security, maintenance
    title = Column(String(256), nullable=False)
    details = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(String(32), default="open")
    # AI annotations
    ai_summary = Column(Text, nullable=True)
    ai_risk_label = Column(String(32), nullable=True)
    ai_recommendations = Column(Text, nullable=True)

class Approval(Base):
    __tablename__ = "approvals"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    finding_id = Column(UUID(as_uuid=True), nullable=False)
    approved = Column(Boolean, default=False)
    approver = Column(String(128))
    approved_at = Column(DateTime(timezone=True))

class Runbook(Base):
    __tablename__ = "runbooks"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    finding_kind = Column(String(64), nullable=False)
    steps = Column(JSON, nullable=False)  # list of steps with dry-run/apply commands
