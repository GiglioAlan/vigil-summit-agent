from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import List, Optional, Dict, Any

from ..database import get_db
from ..models import Lead
from ..schemas import AgentChatRequest, AgentChatResponse
from ..services import EmailService
from ..agent import VigilAgent
from ..agent.agent import RateLimitError

router = APIRouter(prefix="/agent", tags=["agent"])

# In-memory conversation history per session (in prod, use Redis)
_conversations: Dict[str, List] = {}


@router.post("/chat", response_model=AgentChatResponse)
async def chat_with_agent(
    request: AgentChatRequest,
    db: AsyncSession = Depends(get_db)
):
    """Chat interativo com o agente para demos e consultas."""
    session_id = str(request.lead_id) if request.lead_id else "general"
    history = _conversations.get(session_id, [])

    email_service = EmailService()
    agent = VigilAgent(db, email_service)

    try:
        result = await agent.chat(
            message=request.message,
            lead_id=str(request.lead_id) if request.lead_id else None,
            conversation_history=history.copy()
        )
    except RateLimitError as e:
        raise HTTPException(status_code=429, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    _conversations[session_id] = result.get("conversation_history", [])

    return AgentChatResponse(
        response=result["response"],
        actions_taken=result.get("actions_taken", []),
        lead_updated=result.get("lead_updated", False)
    )


@router.delete("/chat/{session_id}/reset")
async def reset_conversation(session_id: str):
    """Reseta o histórico de conversa de uma sessão."""
    _conversations.pop(session_id, None)
    return {"message": "Conversa resetada"}


@router.post("/process-lead/{lead_id}")
async def process_lead(
    lead_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Dispara processamento completo de um lead (enriquecimento + welcome)."""
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    email_service = EmailService()
    agent = VigilAgent(db, email_service)
    try:
        result = await agent.process_new_lead(str(lead_id))
    except RateLimitError as e:
        raise HTTPException(status_code=429, detail=str(e))

    return {
        "message": "Processamento concluído",
        "actions_taken": len(result.get("actions_taken", [])),
        "details": result.get("response", "")[:500]
    }


@router.post("/enrich/{lead_id}")
async def enrich_lead(lead_id: UUID, db: AsyncSession = Depends(get_db)):
    """Enriquece manualmente um lead específico."""
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    email_service = EmailService()
    agent = VigilAgent(db, email_service)
    try:
        result = await agent.enrich_lead(str(lead_id))
    except RateLimitError as e:
        raise HTTPException(status_code=429, detail=str(e))

    return {
        "message": "Enriquecimento concluído",
        "actions": result.get("actions_taken", [])
    }


@router.post("/send-sequence/{lead_id}")
async def send_sequence_step(
    lead_id: UUID,
    phase: str = "pre_event",
    step: int = 1,
    db: AsyncSession = Depends(get_db)
):
    """Executa manualmente um step da régua de comunicação."""
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    email_service = EmailService()
    agent = VigilAgent(db, email_service)
    try:
        result = await agent.run_communication_sequence(
            lead_id=str(lead_id),
            sequence_type=phase,
            step=step
        )
    except RateLimitError as e:
        raise HTTPException(status_code=429, detail=str(e))

    return {
        "message": f"Step {step} da fase {phase} executado",
        "actions": result.get("actions_taken", [])
    }


@router.post("/process-batch")
async def process_batch(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Processa todas as ações pendentes (agendamentos, enriquecimentos)."""
    email_service = EmailService()
    agent = VigilAgent(db, email_service)
    try:
        result = await agent.process_pending_actions()
    except RateLimitError as e:
        raise HTTPException(status_code=429, detail=str(e))

    return {
        "message": "Batch processado",
        "actions_taken": len(result.get("actions_taken", [])),
        "details": result.get("response", "")[:500]
    }


@router.post("/demo/simulate")
async def simulate_demo(
    persona: str = "ciso_banking",
    db: AsyncSession = Depends(get_db)
):
    """Simula um fluxo completo com uma persona sintética para demonstração."""
    from datetime import datetime
    import uuid as uuid_module

    personas = {
        "ciso_banking": {
            "name": "Ricardo Mendes",
            "email": f"ricardo.mendes.demo.{uuid_module.uuid4().hex[:6]}@bancoalpha.com.br",
            "company": "Banco Alpha",
            "role": "CISO",
            "phone": "+55 11 99999-0001"
        },
        "cto_health": {
            "name": "Dra. Amanda Costa",
            "email": f"amanda.costa.demo.{uuid_module.uuid4().hex[:6]}@hospitalsaude.com.br",
            "company": "Hospital Saúde Total",
            "role": "CTO",
            "phone": "+55 11 99999-0002"
        },
        "director_manufacturing": {
            "name": "Paulo Ferreira",
            "email": f"paulo.ferreira.demo.{uuid_module.uuid4().hex[:6]}@metalurgicaabc.com.br",
            "company": "Metalúrgica ABC",
            "role": "Diretor de TI",
            "phone": "+55 11 99999-0003"
        },
        "manager_retail": {
            "name": "Fernanda Lima",
            "email": f"fernanda.lima.demo.{uuid_module.uuid4().hex[:6]}@varejo360.com.br",
            "company": "Varejo 360",
            "role": "Gerente de Segurança da Informação",
            "phone": "+55 11 99999-0004"
        }
    }

    if persona not in personas:
        raise HTTPException(status_code=400, detail=f"Persona inválida. Opções: {list(personas.keys())}")

    persona_data = personas[persona]

    # Create lead
    lead = Lead(
        email=persona_data["email"],
        name=persona_data["name"],
        company=persona_data["company"],
        role=persona_data["role"],
        phone=persona_data["phone"],
        status="registered",
        funnel_stage="captacao",
        source="demo_simulation"
    )
    db.add(lead)
    await db.flush()  # garante que lead.id é gerado antes de criar a Registration

    # Register for event
    from ..models import Event, Registration
    event_result = await db.execute(
        select(Event).where(Event.is_active == True).limit(1)
    )
    event = event_result.scalar_one_or_none()
    if event:
        reg = Registration(lead_id=lead.id, event_id=event.id)
        db.add(reg)

    # Run agent
    email_service = EmailService()
    agent = VigilAgent(db, email_service)
    try:
        agent_result = await agent.process_new_lead(str(lead.id))
    except RateLimitError as e:
        await db.commit()
        raise HTTPException(status_code=429, detail=str(e))

    await db.commit()

    return {
        "persona": persona,
        "lead_created": {
            "id": str(lead.id),
            "name": lead.name,
            "email": lead.email,
            "company": lead.company
        },
        "agent_actions": len(agent_result.get("actions_taken", [])),
        "agent_response_preview": agent_result.get("response", "")[:500],
        "enrichment_done": any(
            a["tool"] == "update_lead_enrichment"
            for a in agent_result.get("actions_taken", [])
        ),
        "email_sent": any(
            a["tool"] == "send_email"
            for a in agent_result.get("actions_taken", [])
        )
    }
