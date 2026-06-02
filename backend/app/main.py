from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
import logging
import os

from .database import create_tables
from .config import settings
from .api import leads_router, agent_router, dashboard_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting Vigil Summit Agent...")
    await create_tables()
    await _seed_event()

    if settings.scheduler_enabled and settings.llm_api_key:
        from .services import scheduler_service, EmailService
        from .database import AsyncSessionLocal
        email_service = EmailService()
        scheduler_service.init(AsyncSessionLocal, email_service)
        scheduler_service.start()
        logger.info("Scheduler started")

    logger.info(f"Vigil Summit Agent ready — {settings.event_name}")
    yield

    # Shutdown
    if settings.scheduler_enabled:
        try:
            from .services import scheduler_service
            scheduler_service.stop()
        except Exception:
            pass


async def _seed_event():
    """Cria o evento principal se não existir."""
    from .database import AsyncSessionLocal
    from .models import Event
    from sqlalchemy import select
    from datetime import datetime

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Event).where(Event.is_active == True))
        if result.scalar_one_or_none():
            return

        event_date = datetime.fromisoformat(settings.event_date + "T09:00:00")
        event = Event(
            name=settings.event_name,
            date=event_date,
            location=settings.event_location,
            address=settings.event_address,
            capacity=settings.event_capacity,
            description=(
                "Evento corporativo exclusivo para CISOs, CTOs e líderes de segurança."
                " Um dia de conteúdo estratégico, networking e demos ao vivo da plataforma Vigil.AI."
            ),
            agenda={
                "08:30": "Credenciamento e café de boas-vindas",
                "09:00": "Abertura: A nova superfície de ataque na Era da IA",
                "09:30": "Painel: CISOs em foco — Liderança em tempos de ameaças de IA",
                "10:30": "Coffee break & Networking",
                "11:00": "Demo ao vivo: Vigil.AI em ação",
                "12:00": "Almoço executivo",
                "13:30": "Workshop: Postura de segurança 2026",
                "14:30": "Mesas redondas por setor",
                "16:00": "Coffee break",
                "16:30": "Encerramento",
                "17:00": "Cocktail & Reuniões one-on-one"
            },
            is_active=True
        )
        db.add(event)
        await db.commit()
        logger.info(f"Event created: {settings.event_name}")


app = FastAPI(
    title="Vigil Summit Agent API",
    description="Agente autônomo de IA para gestão completa do funil do Vigil Summit",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Routes
app.include_router(leads_router, prefix="/api")
app.include_router(agent_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")

# Serve frontend static files
frontend_path = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")


@app.get("/", response_class=HTMLResponse)
async def serve_landing():
    landing_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "frontend", "landing.html"
    )
    if os.path.exists(landing_path):
        with open(landing_path, "r") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Vigil Summit Agent</h1><p>API running at /docs</p>")


@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    dash_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "frontend", "dashboard.html"
    )
    if os.path.exists(dash_path):
        with open(dash_path, "r") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Dashboard</h1>")


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "event": settings.event_name,
        "event_date": settings.event_date,
        "model": settings.agent_model
    }
