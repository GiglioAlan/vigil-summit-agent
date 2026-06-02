import json
import time
import asyncio
from openai import OpenAI
from datetime import datetime
from typing import Optional, Dict, Any, List
from uuid import UUID

from ..config import settings
from .tools import TOOL_DEFINITIONS, execute_tool
from .prompts import SYSTEM_PROMPT


class RateLimitError(Exception):
    """Rate limit da API LLM atingido."""
    pass


def _groq_call_with_retry(client, **kwargs):
    """Chama a API com retry automático em rate limit por minuto.
    Quota diária esgotada falha imediatamente com mensagem clara."""
    for attempt in range(3):
        try:
            return client.chat.completions.create(**kwargs)
        except Exception as e:
            err = str(e)
            is_rate_limit = "429" in err or "rate_limit" in err.lower()
            if not is_rate_limit:
                raise

            # Cota diária esgotada — não adianta tentar de novo
            if "tokens per day" in err or "TPD" in err or "per day" in err:
                raise RateLimitError(
                    "Cota diária de tokens do Groq atingida. "
                    "Aguarde a renovação (meia-noite UTC) ou troque a chave em LLM_API_KEY."
                )

            # Rate limit por minuto — tenta novamente após pausa
            if attempt < 2:
                time.sleep(35)
                continue
            raise RateLimitError("Rate limit por minuto persistente. Tente novamente em 1 minuto.")


class VigilAgent:
    def __init__(self, db_session, email_service=None):
        self.client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
        )
        self.model = settings.agent_model
        self.db = db_session
        self.services = {"email": email_service}
        self.conversation_history: List[Dict] = []

    async def process_new_lead(self, lead_id: str) -> Dict[str, Any]:
        """Processa um novo lead: enriquece e dispara boas-vindas."""
        start_time = time.time()

        task = f"""
        Um novo lead se inscreveu no Vigil Summit. Execute as seguintes etapas:

        1. Use get_lead_context para recuperar os dados do lead {lead_id}
        2. Use search_web para pesquisar informações públicas sobre a empresa e a pessoa
           (nome + empresa, empresa + cibersegurança, empresa + tamanho/setor)
        3. Use update_lead_enrichment para salvar os dados estruturados encontrados
        4. Use send_email para enviar um email de boas-vindas personalizado com:
           - Confirmação de inscrição
           - Destaque de 1-2 sessões relevantes para o perfil
           - Pedido de confirmação de presença
           - Opção de trazer acompanhante
        5. Use schedule_communication para agendar o próximo contato (D-7 do evento)
        6. Use update_lead_status para atualizar o status para "enriched"

        Personalize ao máximo com base nos dados encontrados.
        """

        result = await self._run_agent_task(task, lead_id, "new_lead_processing")
        result["duration_ms"] = int((time.time() - start_time) * 1000)
        return result

    async def run_communication_sequence(self, lead_id: str, sequence_type: str,
                                          step: int = 1, context: Dict = None) -> Dict[str, Any]:
        """Executa um step da régua de comunicação."""
        start_time = time.time()

        if sequence_type == "pre_event":
            task = f"""
            Execute o step {step} da régua pré-evento para o lead {lead_id}.

            1. Use get_lead_context para ver o histórico completo e status atual
            2. Use get_event_info para informações do evento e distância da data
            3. Analise o histórico de comunicação:
               - Abriu emails anteriores? Clicou? Respondeu?
               - Já confirmou presença?
               - Tem acompanhante?
            4. Decida a mensagem mais adequada com base no status:
               - Se nunca abriu nenhum email: assunto completamente diferente, mais direto
               - Se confirmou mas não engajou: foco em conteúdo de valor
               - Se não confirmou: urgência + vagas limitadas (sobraram X vagas)
               - Se <= 3 dias para o evento: logística prática
            5. Use send_email com a mensagem personalizada
            6. Use schedule_communication para o próximo step (se aplicável)

            Contexto adicional: {json.dumps(context or {})}
            """
        else:  # post_event
            task = f"""
            Execute o step {step} da régua pós-evento para o lead {lead_id}.

            1. Use get_lead_context para ver status, presença confirmada, sessões assistidas
            2. Analise: o lead compareceu? Quais sessões? Já respondeu algum follow-up?
            3. Escreva um email de follow-up que:
               - Use dados específicos do evento que o lead vivenciou
               - Conecte o conteúdo da sessão com a plataforma Vigil.AI
               - Proponha próximo passo concreto (demo, reunião, proposta)
               - Use dados do setor/cargo para personalização
            4. Para step 1: agradecimento + destaques + CTA de demo
               Para step 2: conteúdo técnico + caso de uso específico
               Para step 3: case study do setor + ROI estimado
               Para step 4: follow-up final + urgência + meeting link
            5. Use send_email com o conteúdo gerado
            6. Atualize o status se necessário (meeting_scheduled, cold, etc.)

            Contexto: {json.dumps(context or {})}
            """

        result = await self._run_agent_task(task, lead_id, f"{sequence_type}_step_{step}")
        result["duration_ms"] = int((time.time() - start_time) * 1000)
        return result

    async def chat(self, message: str, lead_id: Optional[str] = None,
                   conversation_history: List[Dict] = None) -> Dict[str, Any]:
        """Chat interativo com o agente — para demos e testes."""
        history = conversation_history or []

        context_prefix = ""
        if lead_id:
            context_prefix = f"O usuário está consultando sobre o lead {lead_id}. "

        history.append({
            "role": "user",
            "content": context_prefix + message
        })

        actions_taken = []
        response_text = ""

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history

        response = _groq_call_with_retry(self.client,
            model=self.model,
            max_tokens=4096,
            messages=messages,
            tools=TOOL_DEFINITIONS
        )

        while (response.choices and
               response.choices[0].finish_reason == "tool_calls"):
            assistant_message = response.choices[0].message
            tool_calls = assistant_message.tool_calls or []

            assistant_dict = {
                "role": "assistant",
                "content": assistant_message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in tool_calls
                ]
            }
            history.append(assistant_dict)

            for tool_call in tool_calls:
                tool_input = json.loads(tool_call.function.arguments)
                tool_result = await execute_tool(
                    tool_call.function.name, tool_input, self.db, self.services
                )
                actions_taken.append({
                    "tool": tool_call.function.name,
                    "input": tool_input,
                    "result": tool_result
                })
                history.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(tool_result, ensure_ascii=False, default=str)
                })

            messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history

            response = _groq_call_with_retry(self.client,
                model=self.model,
                max_tokens=4096,
                messages=messages,
                tools=TOOL_DEFINITIONS
            )

        response_text = (response.choices[0].message.content or "") if response.choices else ""
        history.append({"role": "assistant", "content": response_text})

        return {
            "response": response_text,
            "actions_taken": actions_taken,
            "conversation_history": history,
            "tokens_used": (response.usage.prompt_tokens + response.usage.completion_tokens) if response.usage else 0
        }

    async def enrich_lead(self, lead_id: str) -> Dict[str, Any]:
        """Enriquece um lead específico com dados públicos."""
        task = f"""
        Enriqueça o perfil do lead {lead_id}:

        1. Use get_lead_context para obter nome, empresa, cargo e email
        2. Faça 2-3 pesquisas web:
           - "[empresa] + tamanho funcionários setor"
           - "[empresa] + cibersegurança OR LGPD OR ISO 27001"
           - "[nome] + [empresa] + cargo LinkedIn" (se LinkedIn não disponível)
        3. Use update_lead_enrichment com todos os dados estruturados encontrados
        4. Inclua no enrichment_summary um parágrafo útil para personalizar comunicações
        5. Use update_lead_status para status "enriched"

        Seja criterioso — só salve informações que você tem razoável confiança que são corretas.
        """

        return await self._run_agent_task(task, lead_id, "enrichment")

    async def process_pending_actions(self) -> Dict[str, Any]:
        """Processa todas as ações pendentes (agendamentos, enriquecimentos, etc.)."""
        task = """
        Verifique e processe todas as ações pendentes:

        1. Use get_pending_actions com action_type "all"
        2. Para cada item "needs_enrichment": use enrich_lead flow
        3. Para cada "send_scheduled": recupere o contexto e envie a comunicação adequada
        4. Priorize por urgência (event proximity > engagement score)

        Processe até 10 ações por vez para não sobrecarregar.
        """

        return await self._run_agent_task(task, None, "batch_processing")

    async def _run_agent_task(self, task: str, lead_id: Optional[str],
                               action_type: str) -> Dict[str, Any]:
        """Executa uma tarefa do agente com loop de tool use."""
        from ..models import AgentLog

        actions_taken = []
        response_text = ""
        total_tokens = 0

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": task}
        ]

        response = _groq_call_with_retry(self.client,
            model=self.model,
            max_tokens=8192,
            messages=messages,
            tools=TOOL_DEFINITIONS
        )

        if response.usage:
            total_tokens += response.usage.prompt_tokens + response.usage.completion_tokens

        iteration = 0
        max_iterations = 15

        while (response.choices and
               response.choices[0].finish_reason == "tool_calls" and
               iteration < max_iterations):
            iteration += 1
            assistant_message = response.choices[0].message
            tool_calls = assistant_message.tool_calls or []

            messages.append({
                "role": "assistant",
                "content": assistant_message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in tool_calls
                ]
            })

            for tool_call in tool_calls:
                tool_input = json.loads(tool_call.function.arguments)
                tool_result = await execute_tool(
                    tool_call.function.name, tool_input, self.db, self.services
                )
                actions_taken.append({
                    "tool": tool_call.function.name,
                    "input": tool_input,
                    "result": tool_result
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(tool_result, ensure_ascii=False, default=str)
                })

            response = _groq_call_with_retry(self.client,
                model=self.model,
                max_tokens=8192,
                messages=messages,
                tools=TOOL_DEFINITIONS
            )
            if response.usage:
                total_tokens += response.usage.prompt_tokens + response.usage.completion_tokens

        response_text = (response.choices[0].message.content or "") if response.choices else ""

        try:
            log = AgentLog(
                lead_id=UUID(lead_id) if lead_id else None,
                action=action_type,
                input_data={"task": task[:500]},
                output_data={"response": response_text[:1000]},
                tool_calls=actions_taken,
                tokens_used=total_tokens
            )
            self.db.add(log)
            await self.db.commit()
        except Exception:
            pass

        return {
            "success": True,
            "response": response_text,
            "actions_taken": actions_taken,
            "lead_updated": any(
                a["tool"] in ("update_lead_enrichment", "update_lead_status", "send_email")
                for a in actions_taken
            ),
            "tokens_used": total_tokens
        }
