"""
Seed script: popula o banco com leads demo realistas para demonstração.
Uso: python scripts/seed_demo_data.py
"""
import asyncio
import sys
import os
import uuid
from datetime import datetime, timedelta

backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'backend')
sys.path.insert(0, backend_dir)

# Aponta para o mesmo arquivo que o servidor usa
db_path = os.path.join(backend_dir, 'vigil_summit.db')
os.environ.setdefault('DATABASE_URL', f'sqlite+aiosqlite:///{os.path.abspath(db_path)}')

DEMO_LEADS = [
    # Financeiro
    {
        "name": "Ricardo Mendes", "email": "ricardo.mendes@bancoalpha.com.br",
        "company": "Banco Alpha", "role": "CISO", "phone": "+55 11 99100-0001",
        "status": "confirmed", "funnel_stage": "engajamento",
        "company_size": "enterprise", "industry": "financeiro",
        "job_seniority": "c-level", "company_employees": 8000,
        "enrichment_summary": (
            "CISO sênior do Banco Alpha, uma das 20 maiores instituições financeiras do Brasil. "
            "Responsável por uma equipe de 45 profissionais de segurança. A empresa está em processo "
            "de certificação ISO 27001 e tem histórico de investimentos em segurança para atender "
            "regulações do Banco Central. Preocupações principais: LGPD, Open Banking e fraudes via IA."
        ),
        "enrichment_data": {
            "technologies": ["Microsoft Azure", "IBM QRadar", "CrowdStrike"],
            "security_signals": ["ISO 27001 em progresso", "BACEN regulado", "Open Finance participant"],
            "likely_challenges": ["LGPD compliance", "Open Banking security", "AI-powered fraud"],
            "personalization_angles": ["ROI em prevenção de fraude", "conformidade BACEN/LGPD"],
        },
        "engagement_score": 85, "emails_opened": 3,
    },
    # Saúde
    {
        "name": "Dra. Amanda Costa", "email": "amanda.costa@hospitalsaudetotal.com.br",
        "company": "Hospital Saúde Total", "role": "CTO", "phone": "+55 11 99100-0002",
        "status": "enriched", "funnel_stage": "engajamento",
        "company_size": "mid-market", "industry": "saúde",
        "job_seniority": "c-level", "company_employees": 1200,
        "enrichment_summary": (
            "CTO do Hospital Saúde Total, rede com 4 unidades em São Paulo. "
            "Responsável pela transformação digital do hospital, incluindo prontuário eletrônico e "
            "telemedicina. Preocupação crescente com proteção de dados de pacientes (LGPD + HIPAA). "
            "Recentemente sofreu tentativa de ataque ransomware que foi contida."
        ),
        "enrichment_data": {
            "technologies": ["AWS", "Oracle Health", "Microsoft 365"],
            "security_signals": ["Tentativa de ransomware (2024)", "LGPD hospitalar", "telemedicina"],
            "likely_challenges": ["Proteção de dados de pacientes", "sistemas legados", "ransomware"],
            "personalization_angles": ["Proteção contra ransomware hospitalar", "conformidade LGPD saúde"],
        },
        "engagement_score": 60, "emails_opened": 2,
    },
    # Manufatura
    {
        "name": "Paulo Ferreira", "email": "paulo.ferreira@metalurgicaabc.com.br",
        "company": "Metalúrgica ABC", "role": "Diretor de TI", "phone": "+55 11 99100-0003",
        "status": "registered", "funnel_stage": "enriquecimento",
        "company_size": "mid-market", "industry": "manufatura",
        "job_seniority": "director", "company_employees": 600,
        "enrichment_summary": (
            "Diretor de TI da Metalúrgica ABC, empresa do setor siderúrgico com operações em "
            "Guarulhos e Santo André. Converge OT/IT para automação industrial. Preocupação "
            "crescente com segurança de PLCs e SCADA após incidentes em concorrentes."
        ),
        "enrichment_data": {
            "technologies": ["SAP ERP", "Siemens SCADA", "Cisco networking"],
            "security_signals": ["Automação industrial", "OT/IT convergence", "ISO 27001 interest"],
            "likely_challenges": ["OT/IT security", "SCADA vulnerabilities", "supply chain attacks"],
            "personalization_angles": ["Segurança OT/IT integrada", "proteção de SCADA e PLCs"],
        },
        "engagement_score": 25, "emails_opened": 1,
    },
    # Varejo
    {
        "name": "Fernanda Lima", "email": "fernanda.lima@varejo360.com.br",
        "company": "Varejo 360", "role": "Gerente de Segurança da Informação",
        "phone": "+55 11 99100-0004",
        "status": "follow_up", "funnel_stage": "follow_up",
        "company_size": "enterprise", "industry": "varejo",
        "job_seniority": "manager", "company_employees": 3500,
        "enrichment_summary": (
            "Gerente de Segurança da rede varejista Varejo 360, com 120 lojas físicas e "
            "e-commerce. Time de 8 analistas. Principal desafio é proteger dados de 2M+ clientes "
            "e garantir conformidade PCI-DSS para operações de cartão. Buscando automatizar "
            "monitoramento e reduzir dependência de processos manuais."
        ),
        "enrichment_data": {
            "technologies": ["AWS", "Cloudflare", "Splunk (trial)"],
            "security_signals": ["PCI-DSS compliance", "2M+ customers data", "e-commerce growth"],
            "likely_challenges": ["PCI-DSS", "e-commerce fraud", "manual monitoring"],
            "personalization_angles": ["Automação de monitoramento", "PCI-DSS compliance", "redução de trabalho manual"],
        },
        "engagement_score": 70, "emails_opened": 4,
        "attended": True,
    },
    # Governo
    {
        "name": "Carlos Rodrigues", "email": "carlos.rodrigues@prefeiturasp.gov.br",
        "company": "Prefeitura de São Paulo", "role": "Coordenador de Segurança Digital",
        "phone": "+55 11 99100-0005",
        "status": "meeting_scheduled", "funnel_stage": "conversao",
        "company_size": "enterprise", "industry": "governo",
        "job_seniority": "manager", "company_employees": 15000,
        "enrichment_summary": (
            "Coordenador de Segurança Digital da Prefeitura de São Paulo. Responsável por "
            "proteger sistemas críticos que atendem 12M de cidadãos. Em 2024, a cidade sofreu "
            "ataque que derrubou portal de serviços por 3 dias. Forte pressão para modernizar "
            "a postura de segurança e atender LGPD no setor público."
        ),
        "enrichment_data": {
            "technologies": ["Microsoft Azure", "sistemas legados", "TOTVS"],
            "security_signals": ["Ataque real em 2024", "LGPD setor público", "12M cidadãos"],
            "likely_challenges": ["Sistemas legados", "orçamento público limitado", "LGPD"],
            "personalization_angles": ["ROI com budget público", "proteção de serviços críticos"],
        },
        "engagement_score": 95, "emails_opened": 5,
        "attended": True,
    },
    # TI/Tech
    {
        "name": "Bianca Santos", "email": "bianca.santos@fintechpay.com.br",
        "company": "FinTechPay", "role": "Head de Segurança", "phone": "+55 11 99100-0006",
        "status": "attended", "funnel_stage": "follow_up",
        "company_size": "smb", "industry": "financeiro",
        "job_seniority": "director", "company_employees": 180,
        "enrichment_summary": (
            "Head de Segurança da FinTechPay, startup fintech com foco em pagamentos B2B. "
            "Empresa em rápido crescimento (Series A recente). Precisa implementar compliance "
            "para conseguir licença do Banco Central. Time de segurança de 3 pessoas com demanda "
            "de uma empresa enterprise."
        ),
        "enrichment_data": {
            "technologies": ["AWS", "GitHub Actions", "Datadog"],
            "security_signals": ["BACEN license pending", "Series A startup", "rapid growth"],
            "likely_challenges": ["Compliance BACEN", "escalar segurança com time pequeno", "SOC 2"],
            "personalization_angles": ["Escalar segurança com team pequeno", "compliance acelerado"],
        },
        "engagement_score": 78, "emails_opened": 3,
        "attended": True,
    },
    # Leads sem enriquecimento (recém-inscritos)
    {
        "name": "Marcos Oliveira", "email": "marcos.oliveira@construtoraxyz.com.br",
        "company": "Construtora XYZ", "role": "Gerente de TI",
        "status": "registered", "funnel_stage": "captacao",
        "engagement_score": 0, "emails_opened": 0,
    },
    {
        "name": "Juliana Pereira", "email": "juliana.pereira@logisticafull.com.br",
        "company": "Logística Full", "role": "CISO",
        "status": "registered", "funnel_stage": "captacao",
        "engagement_score": 0, "emails_opened": 0,
    },
]

DEMO_COMMUNICATIONS = [
    ("welcome", "pre_event", 1, "sent", "opened"),
    ("confirmation_reminder", "pre_event", 2, "sent", "opened"),
    ("content_teaser", "pre_event", 3, "sent", None),
]


async def seed():
    from app.database import AsyncSessionLocal, create_tables
    from app.models import Lead, Event, Registration, Communication

    await create_tables()

    async with AsyncSessionLocal() as db:
        from sqlalchemy import select

        # Get event
        event_result = await db.execute(select(Event).where(Event.is_active == True).limit(1))
        event = event_result.scalar_one_or_none()
        if not event:
            print("Evento não encontrado — execute o servidor primeiro para criar o evento.")
            return

        created = 0
        for data in DEMO_LEADS:
            # Check if exists
            existing = await db.execute(select(Lead).where(Lead.email == data["email"]))
            if existing.scalar_one_or_none():
                continue

            lead = Lead(
                email=data["email"],
                name=data["name"],
                company=data.get("company"),
                role=data.get("role"),
                phone=data.get("phone"),
                status=data.get("status", "registered"),
                funnel_stage=data.get("funnel_stage", "captacao"),
                company_size=data.get("company_size"),
                industry=data.get("industry"),
                job_seniority=data.get("job_seniority"),
                company_employees=data.get("company_employees"),
                enrichment_summary=data.get("enrichment_summary"),
                enrichment_data=data.get("enrichment_data"),
                engagement_score=data.get("engagement_score", 0),
                emails_opened=data.get("emails_opened", 0),
                registered_at=datetime.utcnow() - timedelta(days=10 + created),
                enriched_at=datetime.utcnow() - timedelta(days=9 + created) if data.get("enrichment_summary") else None,
                source="demo_seed"
            )
            db.add(lead)
            await db.flush()

            # Registration
            attended = data.get("attended", False)
            reg = Registration(
                lead_id=lead.id,
                event_id=event.id,
                confirmed=data.get("status") in ("confirmed", "attended", "follow_up",
                                                   "meeting_scheduled", "converted"),
                confirmed_at=datetime.utcnow() - timedelta(days=8) if data.get("status") != "registered" else None,
                attended=attended,
                check_in_at=datetime.utcnow() - timedelta(days=2) if attended else None,
            )
            db.add(reg)

            # Add some communications
            emails_opened = data.get("emails_opened", 0)
            for i, (msg_type, phase, step, status, open_status) in enumerate(DEMO_COMMUNICATIONS):
                if i >= max(emails_opened, 1):
                    break
                comm = Communication(
                    lead_id=lead.id,
                    channel="email",
                    direction="outbound",
                    subject=f"[{msg_type}] Vigil Summit — {lead.name.split()[0]}",
                    body=f"Corpo do email de {msg_type} personalizado para {lead.name} ({lead.company}).",
                    message_type=msg_type,
                    sequence_step=step,
                    sequence_phase=phase,
                    status=open_status or status,
                    sent_at=datetime.utcnow() - timedelta(days=8 - i),
                    opened_at=datetime.utcnow() - timedelta(days=7 - i) if open_status == "opened" else None,
                )
                db.add(comm)

            created += 1

        await db.commit()
        print(f"Seed concluído: {created} leads criados.")


if __name__ == "__main__":
    asyncio.run(seed())
