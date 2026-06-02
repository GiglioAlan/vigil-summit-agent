import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Boolean, Integer, DateTime, Text, ForeignKey, JSON, Enum, Uuid
)
from sqlalchemy.orm import relationship
from .database import Base
import enum


class LeadStatus(str, enum.Enum):
    registered = "registered"
    enriched = "enriched"
    confirmed = "confirmed"
    attended = "attended"
    follow_up = "follow_up"
    meeting_scheduled = "meeting_scheduled"
    converted = "converted"
    no_show = "no_show"
    cold = "cold"


class FunnelStage(str, enum.Enum):
    captacao = "captacao"
    enriquecimento = "enriquecimento"
    engajamento = "engajamento"
    follow_up = "follow_up"
    conversao = "conversao"


class CommunicationStatus(str, enum.Enum):
    pending = "pending"
    sent = "sent"
    delivered = "delivered"
    opened = "opened"
    clicked = "clicked"
    replied = "replied"
    failed = "failed"
    cancelled = "cancelled"


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    company = Column(String(255))
    role = Column(String(255))
    phone = Column(String(50))
    linkedin_url = Column(String(500))

    # Enrichment data
    company_size = Column(String(50))       # startup/smb/mid-market/enterprise
    industry = Column(String(100))
    job_seniority = Column(String(50))      # c-level/director/manager/analyst
    company_website = Column(String(255))
    company_employees = Column(Integer)
    enrichment_summary = Column(Text)
    enrichment_data = Column(JSON)
    enriched_at = Column(DateTime)

    # Funnel
    status = Column(String(50), default=LeadStatus.registered)
    funnel_stage = Column(String(50), default=FunnelStage.captacao)
    source = Column(String(100), default="landing_page")
    utm_source = Column(String(100))
    utm_medium = Column(String(100))
    utm_campaign = Column(String(100))

    # Engagement scoring
    engagement_score = Column(Integer, default=0)
    emails_opened = Column(Integer, default=0)
    emails_clicked = Column(Integer, default=0)
    last_engaged_at = Column(DateTime)

    # Notes and context
    agent_notes = Column(Text)
    sales_notes = Column(Text)

    # Timestamps
    registered_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    communications = relationship("Communication", back_populates="lead", lazy="selectin")
    registrations = relationship("Registration", back_populates="lead", lazy="selectin")
    scheduled_comms = relationship("ScheduledCommunication", back_populates="lead", lazy="selectin")


class Event(Base):
    __tablename__ = "events"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    date = Column(DateTime, nullable=False)
    location = Column(String(500))
    address = Column(String(500))
    capacity = Column(Integer)
    description = Column(Text)
    agenda = Column(JSON)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    registrations = relationship("Registration", back_populates="event", lazy="selectin")


class Registration(Base):
    __tablename__ = "registrations"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(Uuid(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    event_id = Column(Uuid(as_uuid=True), ForeignKey("events.id"), nullable=False)

    registered_at = Column(DateTime, default=datetime.utcnow)
    confirmed = Column(Boolean, default=False)
    confirmed_at = Column(DateTime)
    attended = Column(Boolean, default=False)
    check_in_at = Column(DateTime)

    companion_name = Column(String(255))
    companion_email = Column(String(255))
    dietary_restrictions = Column(String(255))
    special_requests = Column(Text)
    session_interests = Column(JSON)
    sessions_attended = Column(JSON)

    created_at = Column(DateTime, default=datetime.utcnow)

    lead = relationship("Lead", back_populates="registrations")
    event = relationship("Event", back_populates="registrations")


class Communication(Base):
    __tablename__ = "communications"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(Uuid(as_uuid=True), ForeignKey("leads.id"), nullable=False)

    channel = Column(String(50), default="email")       # email/whatsapp/sms
    direction = Column(String(20), default="outbound")  # outbound/inbound
    subject = Column(String(500))
    body = Column(Text, nullable=False)
    body_html = Column(Text)

    sent_at = Column(DateTime)
    delivered_at = Column(DateTime)
    opened_at = Column(DateTime)
    clicked_at = Column(DateTime)
    replied_at = Column(DateTime)

    status = Column(String(50), default=CommunicationStatus.pending)
    message_type = Column(String(100))    # welcome/confirmation/reminder/day_of/follow_up_1/etc.
    sequence_step = Column(Integer)
    sequence_phase = Column(String(50))   # pre_event/post_event

    external_id = Column(String(255))     # ID from email provider
    extra_data = Column(JSON)

    created_at = Column(DateTime, default=datetime.utcnow)

    lead = relationship("Lead", back_populates="communications")


class ScheduledCommunication(Base):
    __tablename__ = "scheduled_communications"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(Uuid(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    event_id = Column(Uuid(as_uuid=True), ForeignKey("events.id"), nullable=True)

    scheduled_for = Column(DateTime, nullable=False)
    message_type = Column(String(100), nullable=False)
    sequence_phase = Column(String(50))
    sequence_step = Column(Integer)
    status = Column(String(50), default="pending")  # pending/sent/cancelled/skipped
    priority = Column(Integer, default=0)
    context = Column(JSON)

    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)

    lead = relationship("Lead", back_populates="scheduled_comms")


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(Uuid(as_uuid=True), ForeignKey("leads.id"), nullable=True)
    action = Column(String(255), nullable=False)
    input_data = Column(JSON)
    output_data = Column(JSON)
    tool_calls = Column(JSON)
    reasoning = Column(Text)
    tokens_used = Column(Integer)
    duration_ms = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
