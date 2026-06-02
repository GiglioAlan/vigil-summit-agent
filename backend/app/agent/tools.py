import json
import httpx
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from uuid import UUID

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": "Pesquisa informações públicas na web sobre uma empresa ou pessoa. Use para enriquecer perfis de leads.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Query de busca. Ex: 'Nome da Empresa cibersegurança LGPD' ou 'João Silva CISO Empresa X LinkedIn'"
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Número máximo de resultados (1-5)"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_lead_context",
            "description": "Recupera todos os dados e histórico de um lead específico.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "string",
                        "description": "UUID do lead"
                    }
                },
                "required": ["lead_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_lead_enrichment",
            "description": "Atualiza os dados de enriquecimento de um lead com informações pesquisadas.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {"type": "string"},
                    "company_size": {
                        "type": ["string", "null"],
                        "description": "Porte da empresa: startup, smb, mid-market ou enterprise"
                    },
                    "industry": {"type": ["string", "null"]},
                    "job_seniority": {
                        "type": ["string", "null"],
                        "description": "Senioridade: c-level, director, manager, analyst ou other"
                    },
                    "company_website": {"type": ["string", "null"]},
                    "company_employees_estimate": {"type": ["integer", "null"]},
                    "enrichment_summary": {"type": "string"},
                    "enrichment_data": {
                        "description": "Dados estruturados como objeto JSON com tecnologias, desafios, sinais de interesse"
                    }
                },
                "required": ["lead_id", "enrichment_summary"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": "Envia um email personalizado para o lead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {"type": "string"},
                    "subject": {"type": "string"},
                    "body_text": {"type": "string", "description": "Versão texto plano do email"},
                    "body_html": {"type": ["string", "null"], "description": "Versão HTML do email"},
                    "message_type": {
                        "type": "string",
                        "description": "Tipo: welcome/confirmation_reminder/content_teaser/logistics/day_of/follow_up_1/follow_up_2/follow_up_3/follow_up_4"
                    },
                    "sequence_step": {"type": ["integer", "null"]},
                    "sequence_phase": {
                        "type": ["string", "null"],
                        "enum": ["pre_event", "post_event", None]
                    }
                },
                "required": ["lead_id", "subject", "body_text", "message_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_communication",
            "description": "Agenda uma comunicação futura para o lead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {"type": "string"},
                    "days_from_now": {
                        "type": "integer",
                        "description": "Em quantos dias deve ser enviada a comunicação"
                    },
                    "message_type": {"type": "string"},
                    "sequence_phase": {"type": ["string", "null"]},
                    "sequence_step": {"type": ["integer", "null"]},
                    "context": {"description": "Contexto adicional para personalização futura (objeto JSON)"}
                },
                "required": ["lead_id", "days_from_now", "message_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_lead_status",
            "description": "Atualiza o status e estágio do funil do lead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": ["registered", "enriched", "confirmed", "attended", "follow_up",
                                 "meeting_scheduled", "converted", "no_show", "cold"]
                    },
                    "funnel_stage": {
                        "type": "string",
                        "enum": ["captacao", "enriquecimento", "engajamento", "follow_up", "conversao"]
                    },
                    "notes": {"type": ["string", "null"], "description": "Notas do agente sobre a decisão"}
                },
                "required": ["lead_id", "status"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_event_info",
            "description": "Recupera informações completas sobre o Vigil Summit.",
            "parameters": {
                "type": "object",
                "properties": {
                    "include_agenda": {
                        "type": "boolean"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_pending_actions",
            "description": "Lista todos os leads que precisam de ação (comunicações pendentes, sem engajamento, etc.).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {
                        "type": "string",
                        "enum": ["needs_enrichment", "needs_confirmation", "scheduled_comm", "all"]
                    }
                }
            }
        }
    }
]


async def execute_tool(tool_name: str, tool_input: Dict[str, Any], db_session, services: Dict) -> Any:
    """Executa uma ferramenta do agente e retorna o resultado."""

    if tool_name == "search_web":
        return await _search_web(tool_input)
    elif tool_name == "get_lead_context":
        return await _get_lead_context(tool_input["lead_id"], db_session)
    elif tool_name == "update_lead_enrichment":
        return await _update_lead_enrichment(tool_input, db_session)
    elif tool_name == "send_email":
        return await _send_email(tool_input, db_session, services)
    elif tool_name == "schedule_communication":
        return await _schedule_communication(tool_input, db_session)
    elif tool_name == "update_lead_status":
        return await _update_lead_status(tool_input, db_session)
    elif tool_name == "get_event_info":
        return await _get_event_info(tool_input, db_session)
    elif tool_name == "get_pending_actions":
        return await _get_pending_actions(tool_input, db_session)
    else:
        return {"error": f"Ferramenta desconhecida: {tool_name}"}


async def _search_web(inputs: Dict) -> Dict:
    """Pesquisa na web usando DuckDuckGo."""
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS
    query = inputs.get("query", "")
    max_results = inputs.get("max_results", 3)

    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "snippet": r.get("body", ""),
                    "url": r.get("href", "")
                })
        return {"results": results, "query": query}
    except Exception as e:
        return {"results": [], "error": str(e), "query": query}


async def _get_lead_context(lead_id: str, db) -> Dict:
    """Recupera contexto completo do lead."""
    from sqlalchemy import select
    from ..models import Lead, Communication, Registration

    try:
        result = await db.execute(select(Lead).where(Lead.id == UUID(lead_id)))
        lead = result.scalar_one_or_none()
        if not lead:
            return {"error": "Lead não encontrado"}

        comms_result = await db.execute(
            select(Communication)
            .where(Communication.lead_id == UUID(lead_id))
            .order_by(Communication.created_at.desc())
            .limit(10)
        )
        comms = comms_result.scalars().all()

        return {
            "id": str(lead.id),
            "name": lead.name,
            "email": lead.email,
            "company": lead.company,
            "role": lead.role,
            "phone": lead.phone,
            "status": lead.status,
            "funnel_stage": lead.funnel_stage,
            "company_size": lead.company_size,
            "industry": lead.industry,
            "job_seniority": lead.job_seniority,
            "enrichment_summary": lead.enrichment_summary,
            "enrichment_data": lead.enrichment_data,
            "engagement_score": lead.engagement_score,
            "emails_opened": lead.emails_opened,
            "last_engaged_at": lead.last_engaged_at.isoformat() if lead.last_engaged_at else None,
            "agent_notes": lead.agent_notes,
            "registered_at": lead.registered_at.isoformat() if lead.registered_at else None,
            "communications": [
                {
                    "type": c.message_type,
                    "subject": c.subject,
                    "status": c.status,
                    "sent_at": c.sent_at.isoformat() if c.sent_at else None,
                    "opened_at": c.opened_at.isoformat() if c.opened_at else None,
                }
                for c in comms
            ]
        }
    except Exception as e:
        return {"error": str(e)}


async def _update_lead_enrichment(inputs: Dict, db) -> Dict:
    """Atualiza dados de enriquecimento do lead."""
    from sqlalchemy import select
    from ..models import Lead
    from datetime import datetime

    # Mapeamento de company_size em português → enum canônico
    _SIZE_MAP = {
        "pequeno": "smb", "pequena": "smb", "small": "smb",
        "médio": "mid-market", "media": "mid-market", "medio": "mid-market", "medium": "mid-market",
        "grande": "enterprise", "large": "enterprise",
        "startup": "startup", "smb": "smb", "mid-market": "mid-market", "enterprise": "enterprise",
    }
    _SENIORITY_MAP = {
        "c-level": "c-level", "ceo": "c-level", "cto": "c-level", "ciso": "c-level", "coo": "c-level",
        "diretor": "director", "director": "director", "diretora": "director",
        "gerente": "manager", "manager": "manager",
        "analista": "analyst", "analyst": "analyst",
    }

    lead_id = inputs.get("lead_id")
    try:
        result = await db.execute(select(Lead).where(Lead.id == UUID(lead_id)))
        lead = result.scalar_one_or_none()
        if not lead:
            return {"error": "Lead não encontrado"}

        if "company_size" in inputs and inputs["company_size"] is not None:
            raw = str(inputs["company_size"]).lower().strip()
            lead.company_size = _SIZE_MAP.get(raw, "mid-market")
        if "industry" in inputs:
            lead.industry = inputs["industry"]
        if "job_seniority" in inputs and inputs["job_seniority"] is not None:
            raw = str(inputs["job_seniority"]).lower().strip()
            lead.job_seniority = _SENIORITY_MAP.get(raw, inputs["job_seniority"])
        if "company_website" in inputs:
            lead.company_website = inputs["company_website"]
        if "company_employees_estimate" in inputs and inputs["company_employees_estimate"] is not None:
            lead.company_employees = inputs["company_employees_estimate"]
        if "enrichment_summary" in inputs:
            lead.enrichment_summary = inputs["enrichment_summary"]
        if "enrichment_data" in inputs:
            raw_data = inputs["enrichment_data"]
            # modelo pode passar enrichment_data como string JSON
            if isinstance(raw_data, str):
                try:
                    raw_data = json.loads(raw_data)
                except Exception:
                    raw_data = {"raw": raw_data}
            lead.enrichment_data = raw_data

        lead.status = "enriched"
        lead.funnel_stage = "enriquecimento"
        lead.enriched_at = datetime.utcnow()
        lead.updated_at = datetime.utcnow()

        await db.commit()
        return {"success": True, "message": "Enriquecimento atualizado com sucesso"}
    except Exception as e:
        await db.rollback()
        return {"error": str(e)}


async def _send_email(inputs: Dict, db, services: Dict) -> Dict:
    """Envia email e registra a comunicação."""
    from sqlalchemy import select
    from ..models import Lead, Communication
    from datetime import datetime

    lead_id = inputs.get("lead_id")
    try:
        result = await db.execute(select(Lead).where(Lead.id == UUID(lead_id)))
        lead = result.scalar_one_or_none()
        if not lead:
            return {"error": "Lead não encontrado"}

        email_service = services.get("email")
        external_id = None

        if email_service:
            send_result = await email_service.send(
                to=lead.email,
                subject=inputs["subject"],
                body_text=inputs.get("body_text", ""),
                body_html=inputs.get("body_html"),
                lead_id=lead_id
            )
            external_id = send_result.get("id")

        comm = Communication(
            lead_id=UUID(lead_id),
            channel="email",
            direction="outbound",
            subject=inputs["subject"],
            body=inputs.get("body_text", ""),
            body_html=inputs.get("body_html"),
            message_type=inputs.get("message_type"),
            sequence_step=inputs.get("sequence_step"),
            sequence_phase=inputs.get("sequence_phase"),
            status="sent",
            sent_at=datetime.utcnow(),
            external_id=external_id
        )
        db.add(comm)

        # Update lead engagement tracking
        lead.updated_at = datetime.utcnow()
        await db.commit()

        return {
            "success": True,
            "email": lead.email,
            "subject": inputs["subject"],
            "external_id": external_id
        }
    except Exception as e:
        await db.rollback()
        return {"error": str(e)}


async def _schedule_communication(inputs: Dict, db) -> Dict:
    """Agenda comunicação futura."""
    from ..models import ScheduledCommunication
    from datetime import datetime, timedelta

    lead_id = inputs.get("lead_id")
    days = inputs.get("days_from_now", 1)
    scheduled_for = datetime.utcnow() + timedelta(days=days)

    # O modelo pode passar context como string JSON — normalizar para dict
    raw_context = inputs.get("context")
    if isinstance(raw_context, str):
        try:
            raw_context = json.loads(raw_context)
        except Exception:
            raw_context = {"note": raw_context}

    try:
        sched = ScheduledCommunication(
            lead_id=UUID(lead_id),
            scheduled_for=scheduled_for,
            message_type=inputs["message_type"],
            sequence_phase=inputs.get("sequence_phase"),
            sequence_step=inputs.get("sequence_step"),
            status="pending",
            context=raw_context
        )
        db.add(sched)
        await db.commit()

        return {
            "success": True,
            "scheduled_for": scheduled_for.isoformat(),
            "message_type": inputs["message_type"]
        }
    except Exception as e:
        await db.rollback()
        return {"error": str(e)}


async def _update_lead_status(inputs: Dict, db) -> Dict:
    """Atualiza status do lead no funil."""
    from sqlalchemy import select
    from ..models import Lead
    from datetime import datetime

    lead_id = inputs.get("lead_id")
    try:
        result = await db.execute(select(Lead).where(Lead.id == UUID(lead_id)))
        lead = result.scalar_one_or_none()
        if not lead:
            return {"error": "Lead não encontrado"}

        if "status" in inputs:
            lead.status = inputs["status"]
        if "funnel_stage" in inputs:
            lead.funnel_stage = inputs["funnel_stage"]
        if "notes" in inputs:
            existing = lead.agent_notes or ""
            timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M")
            lead.agent_notes = f"{existing}\n[{timestamp}] {inputs['notes']}".strip()
        lead.updated_at = datetime.utcnow()

        await db.commit()
        return {"success": True, "new_status": inputs.get("status")}
    except Exception as e:
        await db.rollback()
        return {"error": str(e)}


async def _get_event_info(inputs: Dict, db) -> Dict:
    """Retorna informações do evento."""
    from ..config import settings
    from datetime import datetime

    event_date = datetime.fromisoformat(settings.event_date)
    days_to_event = (event_date - datetime.utcnow()).days

    agenda = {
        "08:30": "Credenciamento e café de boas-vindas",
        "09:00": "Abertura: A nova superfície de ataque na Era da IA — CEO Vigil.AI",
        "09:30": "Painel: CISOs em foco — Como líderes de segurança estão enfrentando ameaças de IA",
        "10:30": "Coffee break & Networking",
        "11:00": "Demo ao vivo: Vigil.AI em ação — detecção e resposta em tempo real",
        "12:00": "Almoço executivo (convidados + CXOs da Vigil.AI)",
        "13:30": "Workshop: Construindo sua postura de segurança para 2026",
        "14:30": "Mesa redonda por setor: Financeiro | Saúde | Manufatura | Governo",
        "16:00": "Coffee break",
        "16:30": "Encerramento: O futuro da segurança cibernética no Brasil",
        "17:00": "Cocktail & Reuniões one-on-one com especialistas Vigil.AI"
    }

    return {
        "name": settings.event_name,
        "date": settings.event_date,
        "location": settings.event_location,
        "address": settings.event_address,
        "capacity": settings.event_capacity,
        "days_to_event": days_to_event,
        "agenda": agenda if str(inputs.get("include_agenda", True)).lower() != "false" else None,
        "highlights": [
            "Painel exclusivo com CISOs de empresas Fortune 500",
            "Demo ao vivo da plataforma Vigil.AI",
            "Workshop prático de avaliação de postura de segurança",
            "Mesas redondas segmentadas por setor",
            "Cocktail com acesso direto a especialistas"
        ]
    }


async def _get_pending_actions(inputs: Dict, db) -> Dict:
    """Lista leads que precisam de ação."""
    from sqlalchemy import select
    from ..models import Lead, ScheduledCommunication
    from datetime import datetime

    action_type = inputs.get("action_type", "all")
    results = []

    try:
        if action_type in ("needs_enrichment", "all"):
            result = await db.execute(
                select(Lead).where(Lead.status == "registered", Lead.enriched_at == None)
            )
            for lead in result.scalars().all():
                results.append({
                    "action": "needs_enrichment",
                    "lead_id": str(lead.id),
                    "name": lead.name,
                    "email": lead.email,
                    "company": lead.company
                })

        if action_type in ("scheduled_comm", "all"):
            result = await db.execute(
                select(ScheduledCommunication)
                .where(
                    ScheduledCommunication.status == "pending",
                    ScheduledCommunication.scheduled_for <= datetime.utcnow()
                )
            )
            for sched in result.scalars().all():
                results.append({
                    "action": "send_scheduled",
                    "lead_id": str(sched.lead_id),
                    "scheduled_comm_id": str(sched.id),
                    "message_type": sched.message_type
                })

        return {"pending_actions": results, "total": len(results)}
    except Exception as e:
        return {"error": str(e), "pending_actions": []}
