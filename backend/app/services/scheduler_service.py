from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self):
        self.scheduler = AsyncIOScheduler(timezone="America/Sao_Paulo")
        self._db_session_factory = None
        self._email_service = None

    def init(self, db_session_factory, email_service):
        self._db_session_factory = db_session_factory
        self._email_service = email_service

    def start(self):
        # Process pending scheduled communications every 15 minutes
        self.scheduler.add_job(
            self._process_scheduled_comms,
            IntervalTrigger(minutes=15),
            id="process_scheduled_comms",
            replace_existing=True
        )

        # Daily enrichment check at 9am (process any un-enriched leads)
        self.scheduler.add_job(
            self._daily_enrichment_check,
            CronTrigger(hour=9, minute=0),
            id="daily_enrichment",
            replace_existing=True
        )

        # Pre-event D-7 reminder scheduling (runs daily)
        self.scheduler.add_job(
            self._schedule_event_reminders,
            CronTrigger(hour=8, minute=30),
            id="schedule_reminders",
            replace_existing=True
        )

        self.scheduler.start()
        logger.info("Scheduler started")

    def stop(self):
        self.scheduler.shutdown()

    async def _process_scheduled_comms(self):
        """Processa comunicações agendadas que estão no prazo."""
        if not self._db_session_factory:
            return

        async with self._db_session_factory() as db:
            try:
                from sqlalchemy import select
                from ..models import ScheduledCommunication, Lead
                from ..agent import VigilAgent

                result = await db.execute(
                    select(ScheduledCommunication).where(
                        ScheduledCommunication.status == "pending",
                        ScheduledCommunication.scheduled_for <= datetime.utcnow()
                    ).limit(20)
                )
                pending = result.scalars().all()

                if not pending:
                    return

                logger.info(f"Processing {len(pending)} scheduled communications")
                agent = VigilAgent(db, self._email_service)

                for sched in pending:
                    try:
                        phase = sched.sequence_phase or "pre_event"
                        step = sched.sequence_step or 1

                        await agent.run_communication_sequence(
                            lead_id=str(sched.lead_id),
                            sequence_type=phase,
                            step=step,
                            context=sched.context
                        )

                        sched.status = "sent"
                        sched.processed_at = datetime.utcnow()
                        await db.commit()

                    except Exception as e:
                        logger.error(f"Error processing scheduled comm {sched.id}: {e}")
                        sched.status = "failed"
                        await db.commit()

            except Exception as e:
                logger.error(f"Scheduler error: {e}")

    async def _daily_enrichment_check(self):
        """Enriquece leads que ainda não foram enriquecidos."""
        if not self._db_session_factory:
            return

        async with self._db_session_factory() as db:
            try:
                from sqlalchemy import select
                from ..models import Lead
                from ..agent import VigilAgent

                result = await db.execute(
                    select(Lead).where(
                        Lead.status == "registered",
                        Lead.enriched_at == None
                    ).limit(10)
                )
                leads = result.scalars().all()

                if not leads:
                    return

                logger.info(f"Enriching {len(leads)} leads")
                agent = VigilAgent(db, self._email_service)

                for lead in leads:
                    try:
                        await agent.enrich_lead(str(lead.id))
                    except Exception as e:
                        logger.error(f"Error enriching lead {lead.id}: {e}")

            except Exception as e:
                logger.error(f"Daily enrichment error: {e}")

    async def _schedule_event_reminders(self):
        """Agenda lembretes com base na proximidade do evento."""
        if not self._db_session_factory:
            return

        from ..config import settings
        from datetime import datetime

        event_date = datetime.fromisoformat(settings.event_date)
        days_to_event = (event_date - datetime.utcnow()).days

        if days_to_event < 0 or days_to_event > 30:
            return

        async with self._db_session_factory() as db:
            try:
                from sqlalchemy import select
                from ..models import Lead, ScheduledCommunication

                # Get all active leads without a scheduled reminder for the relevant step
                result = await db.execute(
                    select(Lead).where(
                        Lead.status.in_(["registered", "enriched", "confirmed"])
                    )
                )
                leads = result.scalars().all()

                for lead in leads:
                    # Determine which step should be scheduled based on days_to_event
                    if days_to_event == 7:
                        await self._ensure_scheduled(
                            db, str(lead.id), "pre_event_d7", "pre_event", 2, days_from_now=0
                        )
                    elif days_to_event == 3:
                        await self._ensure_scheduled(
                            db, str(lead.id), "pre_event_d3", "pre_event", 3, days_from_now=0
                        )
                    elif days_to_event == 1:
                        await self._ensure_scheduled(
                            db, str(lead.id), "pre_event_d1", "pre_event", 4, days_from_now=0
                        )
                    elif days_to_event == 0:
                        await self._ensure_scheduled(
                            db, str(lead.id), "day_of", "pre_event", 5, days_from_now=0
                        )

                await db.commit()

            except Exception as e:
                logger.error(f"Schedule reminders error: {e}")

    async def _ensure_scheduled(self, db, lead_id: str, message_type: str,
                                  phase: str, step: int, days_from_now: int):
        """Garante que uma comunicação está agendada (sem duplicatas)."""
        from sqlalchemy import select
        from ..models import ScheduledCommunication
        from uuid import UUID

        existing = await db.execute(
            select(ScheduledCommunication).where(
                ScheduledCommunication.lead_id == UUID(lead_id),
                ScheduledCommunication.message_type == message_type,
                ScheduledCommunication.status == "pending"
            )
        )
        if existing.scalar_one_or_none():
            return

        sched = ScheduledCommunication(
            lead_id=UUID(lead_id),
            scheduled_for=datetime.utcnow() + timedelta(days=days_from_now),
            message_type=message_type,
            sequence_phase=phase,
            sequence_step=step,
            status="pending"
        )
        db.add(sched)


scheduler_service = SchedulerService()
