from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from uuid import UUID
from typing import List, Optional

from ..database import get_db
from ..models import Lead, Event, Registration, Communication
from ..schemas import LeadCreate, LeadResponse, LeadDetail, RegistrationCreate, ConfirmAttendance
from ..config import settings

router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("/register", response_model=LeadResponse)
async def register_lead(
    data: LeadCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Registra um novo lead e dispara o processamento do agente."""
    # Check if lead already exists
    existing = await db.execute(select(Lead).where(Lead.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email já cadastrado")

    lead = Lead(
        email=data.email,
        name=data.name,
        company=data.company,
        role=data.role,
        phone=data.phone,
        linkedin_url=data.linkedin_url,
        utm_source=data.utm_source,
        utm_medium=data.utm_medium,
        utm_campaign=data.utm_campaign,
        status="registered",
        funnel_stage="captacao"
    )
    db.add(lead)
    await db.flush()  # get the ID

    # Create registration for the main event
    event_result = await db.execute(
        select(Event).where(Event.is_active == True).order_by(Event.date.asc()).limit(1)
    )
    event = event_result.scalar_one_or_none()

    if event:
        registration = Registration(
            lead_id=lead.id,
            event_id=event.id,
            session_interests=data.session_interests,
            companion_name=data.companion_name,
            companion_email=data.companion_email,
            dietary_restrictions=data.dietary_restrictions,
            special_requests=data.special_requests
        )
        db.add(registration)

    await db.commit()
    await db.refresh(lead)

    # Trigger async agent processing
    if settings.llm_api_key:
        background_tasks.add_task(_process_new_lead_async, str(lead.id))

    return lead


async def _process_new_lead_async(lead_id: str):
    """Processa novo lead de forma assíncrona."""
    from ..database import AsyncSessionLocal
    from ..agent import VigilAgent
    from ..services import EmailService

    async with AsyncSessionLocal() as db:
        try:
            email_service = EmailService()
            agent = VigilAgent(db, email_service)
            await agent.process_new_lead(lead_id)
        except Exception as e:
            print(f"Error processing lead {lead_id}: {e}")


@router.get("/", response_model=List[LeadResponse])
async def list_leads(
    status: Optional[str] = None,
    funnel_stage: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db)
):
    query = select(Lead).order_by(Lead.registered_at.desc())

    if status:
        query = query.where(Lead.status == status)
    if funnel_stage:
        query = query.where(Lead.funnel_stage == funnel_stage)
    if search:
        query = query.where(
            (Lead.name.ilike(f"%{search}%")) |
            (Lead.email.ilike(f"%{search}%")) |
            (Lead.company.ilike(f"%{search}%"))
        )

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{lead_id}", response_model=LeadDetail)
async def get_lead(lead_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado")
    return lead


@router.get("/{lead_id}/communications")
async def get_lead_communications(lead_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Communication)
        .where(Communication.lead_id == lead_id)
        .order_by(Communication.created_at.desc())
    )
    comms = result.scalars().all()
    return [
        {
            "id": str(c.id),
            "channel": c.channel,
            "subject": c.subject,
            "body_preview": (c.body or "")[:200] + "..." if len(c.body or "") > 200 else c.body,
            "status": c.status,
            "message_type": c.message_type,
            "sent_at": c.sent_at.isoformat() if c.sent_at else None,
            "opened_at": c.opened_at.isoformat() if c.opened_at else None
        }
        for c in comms
    ]


@router.post("/{lead_id}/confirm")
async def confirm_attendance(
    lead_id: UUID,
    data: ConfirmAttendance,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    # Update registration
    reg_result = await db.execute(
        select(Registration).where(Registration.lead_id == lead_id)
    )
    reg = reg_result.scalar_one_or_none()

    if reg:
        from datetime import datetime
        reg.confirmed = True
        reg.confirmed_at = datetime.utcnow()
        if data.companion_name:
            reg.companion_name = data.companion_name
        if data.companion_email:
            reg.companion_email = data.companion_email

    lead.status = "confirmed"
    lead.funnel_stage = "engajamento"
    await db.commit()

    return {"message": "Presença confirmada com sucesso!", "lead_id": str(lead_id)}


@router.post("/{lead_id}/check-in")
async def check_in_lead(lead_id: UUID, db: AsyncSession = Depends(get_db)):
    """Registra check-in no evento (usado no dia do evento)."""
    from datetime import datetime

    reg_result = await db.execute(
        select(Registration).where(Registration.lead_id == lead_id)
    )
    reg = reg_result.scalar_one_or_none()
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado")

    reg.attended = True
    reg.check_in_at = datetime.utcnow()

    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if lead:
        lead.status = "attended"
        lead.funnel_stage = "follow_up"

    await db.commit()
    return {"message": "Check-in realizado!", "check_in_at": reg.check_in_at.isoformat()}
