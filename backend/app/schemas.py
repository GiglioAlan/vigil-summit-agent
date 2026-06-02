from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class LeadCreate(BaseModel):
    email: EmailStr
    name: str
    company: str
    role: str
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    session_interests: Optional[List[str]] = None
    companion_name: Optional[str] = None
    companion_email: Optional[EmailStr] = None
    dietary_restrictions: Optional[str] = None
    special_requests: Optional[str] = None


class LeadResponse(BaseModel):
    id: UUID
    email: str
    name: str
    company: Optional[str]
    role: Optional[str]
    phone: Optional[str]
    status: str
    funnel_stage: str
    engagement_score: int
    company_size: Optional[str]
    industry: Optional[str]
    job_seniority: Optional[str]
    enrichment_summary: Optional[str]
    registered_at: datetime
    enriched_at: Optional[datetime]

    class Config:
        from_attributes = True


class LeadDetail(LeadResponse):
    enrichment_data: Optional[Dict[str, Any]]
    agent_notes: Optional[str]
    emails_opened: int
    emails_clicked: int
    last_engaged_at: Optional[datetime]


class CommunicationResponse(BaseModel):
    id: UUID
    channel: str
    direction: str
    subject: Optional[str]
    body: str
    status: str
    message_type: Optional[str]
    sent_at: Optional[datetime]
    opened_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class RegistrationCreate(BaseModel):
    lead_id: UUID
    event_id: UUID
    session_interests: Optional[List[str]] = None
    companion_name: Optional[str] = None
    companion_email: Optional[EmailStr] = None
    dietary_restrictions: Optional[str] = None
    special_requests: Optional[str] = None


class ConfirmAttendance(BaseModel):
    lead_id: UUID
    event_id: UUID
    companion_name: Optional[str] = None
    companion_email: Optional[EmailStr] = None


class AgentChatRequest(BaseModel):
    message: str
    lead_id: Optional[UUID] = None
    context: Optional[Dict[str, Any]] = None


class AgentChatResponse(BaseModel):
    response: str
    actions_taken: List[Dict[str, Any]] = []
    lead_updated: bool = False


class DashboardStats(BaseModel):
    total_leads: int
    by_status: Dict[str, int]
    by_stage: Dict[str, int]
    confirmed_count: int
    attended_count: int
    meetings_scheduled: int
    attendance_rate: float
    conversion_rate: float
    emails_sent: int
    emails_opened: int
    avg_engagement_score: float


class LeadFilter(BaseModel):
    status: Optional[str] = None
    funnel_stage: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    search: Optional[str] = None
    page: int = 1
    page_size: int = 20


class SimulateLeadRequest(BaseModel):
    persona: str  # ciso_banking / cto_health / director_manufacturing / etc.
    email: Optional[EmailStr] = None


class BulkActionRequest(BaseModel):
    lead_ids: List[UUID]
    action: str  # send_reminder / mark_attended / trigger_followup


class EventCreate(BaseModel):
    name: str
    date: datetime
    location: str
    address: str
    capacity: int
    description: Optional[str] = None
    agenda: Optional[Dict[str, Any]] = None
