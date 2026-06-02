from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case
from typing import Optional
from datetime import datetime, timedelta

from ..database import get_db
from ..models import Lead, Communication, Registration, AgentLog
from ..config import settings

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def verify_dashboard_access(x_dashboard_password: Optional[str] = Header(None)):
    if x_dashboard_password != settings.dashboard_password:
        raise HTTPException(status_code=401, detail="Acesso não autorizado")
    return True


@router.get("/stats")
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_dashboard_access)
):
    """Retorna estatísticas completas do funil."""

    # Count by status
    status_result = await db.execute(
        select(Lead.status, func.count(Lead.id).label("count"))
        .group_by(Lead.status)
    )
    by_status = {row.status: row.count for row in status_result}

    # Count by funnel stage
    stage_result = await db.execute(
        select(Lead.funnel_stage, func.count(Lead.id).label("count"))
        .group_by(Lead.funnel_stage)
    )
    by_stage = {row.funnel_stage: row.count for row in stage_result}

    total_leads = sum(by_status.values())
    confirmed = by_status.get("confirmed", 0) + by_status.get("attended", 0) + \
                by_status.get("meeting_scheduled", 0) + by_status.get("converted", 0)
    attended = by_status.get("attended", 0) + by_status.get("meeting_scheduled", 0) + \
               by_status.get("converted", 0)
    meetings = by_status.get("meeting_scheduled", 0) + by_status.get("converted", 0)

    # Email stats
    email_result = await db.execute(
        select(
            func.count(Communication.id).label("sent"),
            func.sum(case((Communication.opened_at != None, 1), else_=0)).label("opened")
        ).where(Communication.channel == "email", Communication.direction == "outbound")
    )
    email_stats = email_result.one()
    emails_sent = email_stats.sent or 0
    emails_opened = int(email_stats.opened or 0)

    # Avg engagement score
    avg_result = await db.execute(
        select(func.avg(Lead.engagement_score).label("avg_score"))
    )
    avg_score = float(avg_result.scalar() or 0)

    return {
        "total_leads": total_leads,
        "by_status": by_status,
        "by_stage": by_stage,
        "confirmed_count": confirmed,
        "attended_count": attended,
        "meetings_scheduled": meetings,
        "attendance_rate": round((attended / confirmed * 100) if confirmed > 0 else 0, 1),
        "confirmation_rate": round((confirmed / total_leads * 100) if total_leads > 0 else 0, 1),
        "conversion_rate": round((meetings / attended * 100) if attended > 0 else 0, 1),
        "emails_sent": emails_sent,
        "emails_opened": emails_opened,
        "email_open_rate": round((emails_opened / emails_sent * 100) if emails_sent > 0 else 0, 1),
        "avg_engagement_score": round(avg_score, 1),
        "capacity_used": round((total_leads / settings.event_capacity * 100), 1)
    }


@router.get("/funnel")
async def get_funnel_data(
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_dashboard_access)
):
    """Dados detalhados do funil para visualização."""
    stages = [
        ("captacao", "Captação"),
        ("enriquecimento", "Enriquecimento"),
        ("engajamento", "Engajamento"),
        ("follow_up", "Follow-up"),
        ("conversao", "Conversão")
    ]

    result = []
    for stage_id, stage_name in stages:
        count_result = await db.execute(
            select(func.count(Lead.id)).where(Lead.funnel_stage == stage_id)
        )
        count = count_result.scalar() or 0

        # Get leads in this stage
        leads_result = await db.execute(
            select(Lead.name, Lead.company, Lead.status, Lead.industry, Lead.engagement_score)
            .where(Lead.funnel_stage == stage_id)
            .order_by(Lead.engagement_score.desc())
            .limit(5)
        )
        top_leads = [
            {"name": r.name, "company": r.company, "status": r.status,
             "industry": r.industry, "score": r.engagement_score}
            for r in leads_result
        ]

        result.append({
            "stage": stage_id,
            "name": stage_name,
            "count": count,
            "top_leads": top_leads
        })

    return {"funnel": result}


@router.get("/leads/recent")
async def get_recent_leads(
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_dashboard_access)
):
    """Leads mais recentes para o dashboard."""
    result = await db.execute(
        select(Lead).order_by(Lead.registered_at.desc()).limit(limit)
    )
    leads = result.scalars().all()

    return [
        {
            "id": str(l.id),
            "name": l.name,
            "company": l.company,
            "role": l.role,
            "status": l.status,
            "industry": l.industry,
            "company_size": l.company_size,
            "engagement_score": l.engagement_score,
            "registered_at": l.registered_at.isoformat() if l.registered_at else None
        }
        for l in leads
    ]


@router.get("/communications/timeline")
async def get_communication_timeline(
    days: int = 7,
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_dashboard_access)
):
    """Timeline de comunicações dos últimos N dias."""
    since = datetime.utcnow() - timedelta(days=days)

    result = await db.execute(
        select(Communication)
        .where(Communication.created_at >= since)
        .order_by(Communication.created_at.desc())
        .limit(50)
    )
    comms = result.scalars().all()

    return [
        {
            "id": str(c.id),
            "lead_id": str(c.lead_id),
            "type": c.message_type,
            "subject": c.subject,
            "status": c.status,
            "channel": c.channel,
            "sent_at": c.sent_at.isoformat() if c.sent_at else None,
            "opened_at": c.opened_at.isoformat() if c.opened_at else None
        }
        for c in comms
    ]


@router.get("/agent/logs")
async def get_agent_logs(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_dashboard_access)
):
    """Logs de ações do agente para auditoria."""
    result = await db.execute(
        select(AgentLog).order_by(AgentLog.created_at.desc()).limit(limit)
    )
    logs = result.scalars().all()

    return [
        {
            "id": str(l.id),
            "lead_id": str(l.lead_id) if l.lead_id else None,
            "action": l.action,
            "tools_used": [t.get("tool") for t in (l.tool_calls or [])],
            "tokens_used": l.tokens_used,
            "created_at": l.created_at.isoformat()
        }
        for l in logs
    ]


@router.get("/industry-breakdown")
async def get_industry_breakdown(
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_dashboard_access)
):
    """Breakdown de leads por setor."""
    result = await db.execute(
        select(Lead.industry, func.count(Lead.id).label("count"))
        .where(Lead.industry != None)
        .group_by(Lead.industry)
        .order_by(func.count(Lead.id).desc())
    )
    return [{"industry": r.industry, "count": r.count} for r in result]


@router.post("/track/open/{lead_id}")
async def track_email_open(lead_id: str, db: AsyncSession = Depends(get_db)):
    """Pixel de rastreamento de abertura de email."""
    from sqlalchemy import select, update
    from ..models import Lead, Communication
    from uuid import UUID as UUIDType

    try:
        # Update the most recent communication for this lead
        comm_result = await db.execute(
            select(Communication)
            .where(
                Communication.lead_id == UUIDType(lead_id),
                Communication.direction == "outbound",
                Communication.opened_at == None
            )
            .order_by(Communication.sent_at.desc())
            .limit(1)
        )
        comm = comm_result.scalar_one_or_none()
        if comm:
            comm.opened_at = datetime.utcnow()
            comm.status = "opened"

        # Update lead engagement
        lead_result = await db.execute(select(Lead).where(Lead.id == UUIDType(lead_id)))
        lead = lead_result.scalar_one_or_none()
        if lead:
            lead.emails_opened = (lead.emails_opened or 0) + 1
            lead.engagement_score = min(100, (lead.engagement_score or 0) + 5)
            lead.last_engaged_at = datetime.utcnow()

        await db.commit()
    except Exception:
        pass

    # Return 1x1 transparent GIF
    from fastapi.responses import Response
    gif_bytes = (
        b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00"
        b"!\xf9\x04\x00\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01"
        b"\x00\x00\x02\x02D\x01\x00;"
    )
    return Response(content=gif_bytes, media_type="image/gif")
