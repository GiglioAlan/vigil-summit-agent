from pydantic_settings import BaseSettings
from pathlib import Path
from typing import Optional

# Garante que o DB fique sempre em backend/, independente do CWD
_DEFAULT_DB = Path(__file__).resolve().parent.parent / "vigil_summit.db"


class Settings(BaseSettings):
    # App
    app_name: str = "Vigil Summit Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    secret_key: str = "vigil-summit-secret-change-in-production"
    dashboard_password: str = "vigil2026"

    # Database
    database_url: str = f"sqlite+aiosqlite:///{_DEFAULT_DB}"

    # LLM
    llm_api_key: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"

    # Resend (email)
    resend_api_key: str = ""
    email_from: str = "Vigil Summit <noreply@vigilsummit.com.br>"
    email_reply_to: str = "contato@vigil.ai"

    # Event config
    event_name: str = "Vigil Summit — Segurança para a Era da IA"
    event_date: str = "2026-07-15"
    event_location: str = "Hotel Unique, São Paulo — SP"
    event_capacity: int = 120
    event_address: str = "Av. Brigadeiro Luís Antônio, 4700 — Jardim Paulista"

    # Agent config
    agent_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    enrichment_enabled: bool = True
    scheduler_enabled: bool = True

    # Frontend
    frontend_base_url: str = "http://localhost:8000"

    class Config:
        env_file = (".env", "../.env")
        extra = "ignore"


settings = Settings()
