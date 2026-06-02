# Vigil Summit Agent — Documentação Técnica

> Agente autônomo de IA para gestão completa do funil de leads do **Vigil Summit 2026 — Segurança para a Era da IA**

---

## Sumário

1. [Acesso Rápido para Teste](#1-acesso-rápido-para-teste)
2. [Arquitetura da Solução](#2-arquitetura-da-solução)
3. [Stack Tecnológico Justificado](#3-stack-tecnológico-justificado)
4. [Réguas de Comunicação](#4-réguas-de-comunicação)
5. [Estratégia de Dados e Personalização](#5-estratégia-de-dados-e-personalização)
6. [Decisões Estratégicas e Racional](#6-decisões-estratégicas-e-racional)
7. [Plano de Execução — Primeiros 5 Dias](#7-plano-de-execução--primeiros-5-dias)
8. [Escala para 10 Eventos Simultâneos](#8-escala-para-10-eventos-simultâneos)
9. [Setup Local](#9-setup-local)
10. [Estrutura do Projeto](#10-estrutura-do-projeto)

---

## 1. Acesso Rápido para Teste

### Setup em 4 comandos (sem Docker)

```bash
git clone <repo>
cd vigil-summit-agent
cp .env.example .env
# Edite .env e adicione: LLM_API_KEY=gsk_...  ← chave Groq gratuita em console.groq.com

cd backend && pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload --port 8000
```

Acesse:
- **Landing page (inscrição):** http://localhost:8000
- **Dashboard:** http://localhost:8000/dashboard (senha: `vigil2026`)
- **API Docs (Swagger):** http://localhost:8000/docs

### Endpoints principais para teste

```bash
# Inscrever um lead
curl -X POST http://localhost:8000/api/leads/register \
  -H "Content-Type: application/json" \
  -d '{"name":"João Silva","email":"joao@empresa.com","company":"Empresa X","role":"CISO"}'

# Simular um lead completo (persona sintética)
curl -X POST "http://localhost:8000/api/agent/demo/simulate?persona=ciso_banking"

# Chat com o agente
curl -X POST http://localhost:8000/api/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Quais leads ainda não confirmaram presença?"}'

# Processar lote de ações pendentes
curl -X POST http://localhost:8000/api/agent/process-batch

# Dashboard stats (senha no header)
curl http://localhost:8000/api/dashboard/stats \
  -H "X-Dashboard-Password: vigil2026"
```

### Personas disponíveis para demo
| Persona | Perfil |
|---------|--------|
| `ciso_banking` | CISO · Banco Alpha · Enterprise |
| `cto_health` | CTO · Hospital Saúde Total · Mid-market |
| `director_manufacturing` | Diretor de TI · Metalúrgica ABC · Manufatura |
| `manager_retail` | Gerente de Segurança · Varejo 360 · Enterprise |

### Acesso para o time Pareto

Para teste sem configuração local, **entre em contato pelo e-mail do desafio** para receber acesso temporário ao ambiente de staging. O e-mail `ramon@pareto.io` pode ser usado para criar um lead de teste diretamente:

```bash
curl -X POST http://localhost:8000/api/leads/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Ramon Pareto","email":"ramon@pareto.io","company":"Pareto","role":"AI Engineer"}'
```

O agente irá enriquecer o perfil, enviar e-mail de boas-vindas (ou log no console se sem chave Resend) e agendar as comunicações da régua pré-evento automaticamente.

### Conversa demonstrável — transcrição real do agente

Execução real capturada com `persona=ciso_banking` (agente usando 8 ferramentas sequencialmente):

```
POST /api/agent/demo/simulate?persona=ciso_banking

Lead criado: Ricardo Mendes — Banco Alpha
Ferramentas executadas pelo agente (em ordem):

1. get_lead_context(lead_id="...")
   → Retorna: nome, email, cargo, empresa do lead recém-criado

2. search_web("Ricardo Mendes Banco Alpha")
   → Pesquisa pública no DuckDuckGo

3. search_web("Banco Alpha cibersegurança")
   → Retorna: notícias e contexto de segurança do banco

4. search_web("Banco Alpha tamanho empresa")
   → Retorna: porte, funcionários, setor

5. update_lead_enrichment(
     company_size="enterprise",
     industry="financeiro",
     job_seniority="c-level",
     enrichment_summary="CISO de instituição financeira de grande porte..."
   )
   → Lead atualizado: status → "enriched"

6. send_email(
     subject="Ricardo, seu lugar no Vigil Summit está confirmado",
     message_type="welcome",
     body_text="Ricardo, como CISO responsável pela segurança de uma
     instituição financeira regulada pelo BACEN, você sabe que o cenário
     de ameaças está evoluindo mais rápido do que os frameworks tradicionais
     conseguem acompanhar. O Vigil Summit foi desenhado exatamente para isso..."
   )
   → Email enviado (ou logado no console se sem chave Resend)

7. schedule_communication(days_from_now=7, message_type="confirmation_reminder")
   → Agendado: D-7 do evento

8. update_lead_status(status="enriched", funnel_stage="enriquecimento")
   → Funil atualizado

Resposta final do agente: "Todas as etapas executadas com sucesso."
Tempo total: ~15 segundos (inclui 3 buscas web reais)
```

---

## 2. Arquitetura da Solução

### Diagrama de Alto Nível

```
┌─────────────────────────────────────────────────────────────────────┐
│                         ENTRADA DE LEADS                             │
│  Landing Page HTML ──► POST /api/leads/register ──► PostgreSQL      │
│  (UTM tracking, session_interests, companion)                        │
└────────────────────────────┬────────────────────────────────────────┘
                             │ trigger assíncrono
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│         AGENTE VIGIL (llama-4-scout-17b via Groq — gratuito)         │
│                                                                      │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────────────┐  │
│  │  Tool Use   │  │  Tool Use    │  │        Tool Use            │  │
│  │ search_web  │  │update_lead   │  │       send_email           │  │
│  │ (DuckDuckGo)│  │ _enrichment  │  │   schedule_communication   │  │
│  └─────────────┘  └──────────────┘  └────────────────────────────┘  │
│                                                                      │
│  System Prompt: contexto do evento, personas, regras de negócio      │
│  Loop de tool use: até 15 iterações por tarefa                       │
└────────────────────────────┬────────────────────────────────────────┘
                             │
          ┌──────────────────┼──────────────────┐
          ▼                  ▼                  ▼
┌─────────────────┐  ┌──────────────┐  ┌──────────────────────┐
│   PostgreSQL    │  │ Resend Email │  │   APScheduler        │
│   (leads,       │  │ (3000/mês    │  │   (D-14, D-7, D-3,   │
│    comms,       │  │  free tier)  │  │    D-1, D+1...D+14)  │
│    agent_logs)  │  └──────────────┘  └──────────────────────┘
└─────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    DASHBOARD DE MONITORAMENTO                        │
│  /dashboard · senha protegida · atualização em tempo real            │
│  Funil | Leads | Chat com agente | Timeline de comunicações          │
└─────────────────────────────────────────────────────────────────────┘
```

### Camadas da Aplicação

| Camada | Componente | Responsabilidade |
|--------|-----------|-----------------|
| **Entrada** | Landing Page HTML + FastAPI | Captura de leads com validação |
| **Orquestração** | FastAPI + APScheduler | Roteamento e agendamento de tarefas |
| **Inteligência** | llama-4-scout-17b (Groq) + Tool Use | Enriquecimento, personalização, decisões |
| **Persistência** | PostgreSQL + SQLAlchemy | Leads, comunicações, logs do agente |
| **Comunicação** | Resend (email) | Envio de emails transacionais |
| **Monitoramento** | Dashboard HTML + REST API | Visibilidade do funil em tempo real |

### Fluxo por Fase do Funil

```
CAPTAÇÃO          ENRIQUECIMENTO        ENGAJAMENTO PRÉ         FOLLOW-UP PÓS
─────────         ──────────────        ───────────────         ─────────────
Lead preenche  →  search_web ×3     →   D-14: Welcome       →   D+1: Thank you
formulário        DuckDuckGo            D-7:  Teaser             D+3: Use case
                  Claude extrai         D-3:  Logistics          D+7: Case study
                  estrutura:            D-1:  Final reminder     D+14: Meeting push
                  setor, porte,         D-0:  Day-of morning
                  senioridade,
                  tecnologias
```

---

## 3. Stack Tecnológico Justificado

### LLM: meta-llama/llama-4-scout-17b-16e-instruct via Groq (gratuito)

**Por quê Groq + Llama 4 Scout para este MVP:**
- **Gratuito**: Groq oferece free tier com limite diário generoso — suficiente para todos os fluxos do evento
- **API OpenAI-compatível**: o cliente `openai` Python se conecta ao Groq com mudança apenas de `base_url`, sem reescrever o loop de tool use
- **Performance**: Groq usa hardware LPU dedicado — latência de ~200ms por call, ideal para agentes com múltiplas iterações de tool use
- **Llama 4 Scout (17B MoE)**: suporte robusto a tool use/function calling; excelente para seguir instruções complexas de régua de negócios

**Para produção — escolha ideal: Claude Sonnet 4.6 (Anthropic)**

O desafio Pareto prioriza o ecossistema Anthropic, e a arquitetura já está preparada para a migração: basta mudar `LLM_BASE_URL` e `LLM_API_KEY` no `.env`:

```bash
LLM_API_KEY=sk-ant-...
LLM_BASE_URL=https://api.anthropic.com/v1
AGENT_MODEL=claude-sonnet-4-6
```

Vantagens do Claude em produção:
- **Tool use nativo**: padrão `tools` da API Anthropic mais estruturado para agentes com múltiplas ferramentas
- **200k context window**: histórico completo do lead + todas as ferramentas em uma única chamada
- **Raciocínio estruturado**: melhor aderência a réguas de negócio complexas com múltiplas condições

Alternativa considerada: **GPT-4o** — descartada por não estar no ecossistema Anthropic solicitado.

### Framework de Agente: Anthropic SDK Nativo

**Por quê não LangChain/CrewAI:** Frameworks adicionam abstração sem benefício aqui.
- O loop de tool use deste agente é simples: até 15 iterações, ferramentas bem definidas
- LangChain adicionaria ~5MB de dependências e uma camada de debugging difícil
- CrewAI é excelente para múltiplos agentes cooperativos — não é o caso aqui (um agente, múltiplos leads)
- SDK nativo = controle total sobre o prompt, os tokens e o retry logic

### Backend: FastAPI

- Async nativo (crucial para I/O pesado: banco, email, web search)
- Pydantic para validação de entrada — protege contra dados malformados no funil
- OpenAPI automático para documentação e testes

### Banco de Dados: PostgreSQL

**Por quê não MongoDB:** Os dados de leads têm relacionamentos claros (lead → communications, lead → registrations). SQL com JOINs é mais natural e o dashboard depende de agregações complexas (GROUP BY status, SUM de emails abertos) que são mais performáticas em SQL.

**Schema otimizado:**
- `JSONB` para `enrichment_data` (dados semi-estruturados, variáveis por lead)
- `UUID` como PK (evita colisão em cenário de escala multi-tenant)
- Índices em `email`, `status`, `funnel_stage` para queries do dashboard

### Email: Resend

- Free tier: 3.000 emails/mês (suficiente para evento de 120 pessoas + todas as réguas)
- API simples, logs de bounce/open nativos
- Suporte a HTML rico para templates de email profissionais
- Alternativa: SendGrid (mais robusto em escala, mais caro)

### Canal de Comunicação: Email (decisão estratégica)

**Por que email e não WhatsApp:**
O público-alvo (CISOs, CTOs, Diretores) usa email como canal profissional primário. WhatsApp, embora com taxa de abertura maior (~90% vs ~25%), tem resistência cultural em contextos corporativos B2B de alta senioridade — é percebido como invasivo para primeiro contato. Email permite:
- HTML rico com branding
- Tracking de abertura via pixel
- Links rastreáveis por UTM
- Facilidade de encaminhar para equipe

**WhatsApp** está previsto na arquitetura como canal secundário (via Twilio/Z-API) para:
- Lembrete D-1 (alta urgência, texto curto)
- Follow-up D+3 se email não aberto

### Scheduler: APScheduler

- Async nativo com `AsyncIOScheduler`
- Suporte a cron expressions para timing preciso
- Sem necessidade de Redis/Celery para o volume do evento (120 leads)
- Para escala (10k leads+): migrar para Celery + Redis

### Infraestrutura: Docker Compose

- Setup local em um comando
- PostgreSQL isolado
- Fácil migrar para Docker Swarm ou ECS em produção

---

## 4. Réguas de Comunicação

### Régua Pré-Evento (D-14 ao Dia do Evento)

```
INSCRIÇÃO
    │
    ├─► [IMEDIATO] Trigger: process_new_lead()
    │   └── Enriquecimento → Welcome Email personalizado
    │       → Agendamento de D-7
    │
D-14 ──► Welcome + Confirmação
    │   Segmentação por cargo:
    │   • C-level: foco em networking exclusivo + painel de líderes
    │   • Directors: foco em workshop prático + casos do setor
    │   • Managers: foco em demo técnica + automação
    │   CTA: "Confirme sua presença"
    │
    │   [REGRA] Se não abriu em 48h → subject alternativo + shorter copy
    │
D-7 ──► Teaser de Conteúdo
    │   Condição A (não confirmou): urgência + vagas restantes (simuladas)
    │   Condição B (confirmou): conteúdo exclusivo do setor
    │   Condição C (abriu D-14 mas não clicou): destaque diferente
    │   Opcional: "Quer trazer um acompanhante? Ainda temos vagas."
    │
D-3 ──► Logística + O que esperar
    │   Conteúdo: endereço, horário, dress code, parking gratuito
    │   Personalização: sessão mais relevante para o perfil
    │   [REGRA] Se 0 emails abertos → alert para SDR ligar
    │
D-1 ──► Lembrete Final
    │   Texto curto, mobile-first
    │   Anexo: agenda do dia em PDF
    │   CTA: "Adicionar ao calendário" (ICS link)
    │
D-0 ──► Bom dia! (07h30)
    │   Nome, horário de credenciamento
    │   Link de como chegar (Google Maps)
    │   Código de desconto valet parking
```

**Exemplo de mensagem personalizada (D-7, CISO Banking):**

> **Assunto:** Ricardo, o regulador bateu na sua porta antes do hacker
>
> Ricardo,
>
> Com o Open Finance acelerando e o BACEN apertando os requisitos de segurança, você sabe que a janela para modernizar sua postura de segurança está fechando.
>
> No Vigil Summit, o painel das 9h30 vai reunir CISOs de 3 dos 10 maiores bancos do Brasil para debater exatamente isso: como manter compliance com BACEN e LGPD enquanto os vetores de ataque baseados em IA multiplicam.
>
> Você está confirmado para o almoço executivo? Ainda tenho uma mesa reservada para você e mais um acompanhante da sua equipe.
>
> [Confirmar presença →]
>
> Nos vemos em 7 dias.

### Régua Pós-Evento (D+1 ao D+21)

```
DIA DO EVENTO
    │
    ├─► Check-in registrado? (attended = True/False)
    │
D+1 ──► [SE PRESENTE] Obrigado + Destaques
    │   Personalizado por sessão assistida
    │   NPS simples: "Como você avalia o evento? 1-5"
    │   CTA suave: "Ficou com alguma dúvida sobre a plataforma?"
    │
    │   [SE AUSENTE] "Sentimos sua falta"
    │   + Resumo do que aconteceu
    │   + Oferta de demo privada exclusiva
    │
D+3 ──► Conteúdo Técnico Relevante
    │   Caso de uso específico do setor do lead
    │   Ex: CISO Banking → "Como o Banco Inter reduziu MTTR em 68% com Vigil.AI"
    │   Ex: CTO Saúde → "Por que hospitais são alvos favoritos de ransomware (e como se defender)"
    │   CTA: "Quer ver como isso funcionaria no Banco Alpha?" + Calendly
    │
D+7 ──► Case Study + ROI Calculator
    │   Case study do setor em PDF
    │   ROI estimado baseado no tamanho da empresa:
    │   • Enterprise (1000+): "Empresas do porte da [empresa] economizam em média R$2.8M/ano"
    │   • Mid-market: "Para empresas de ~600 funcionários, o ROI médio é de 340% no primeiro ano"
    │   CTA: "Reunião de 30 min para calcular o ROI específico para vocês"
    │
D+14 ──► Follow-up Final
    │   Urgência: "Nossa agenda de implementações para Q3 está quase cheia"
    │   Proposta de valor final + diferenciação da concorrência
    │   CTA: "Me manda um WhatsApp aqui: [número]" (canal alternativo)
    │
D+21 ──► [SE AINDA SEM RESPOSTA]
    │   Atualiza status: "cold" ou "nurturing"
    │   Move para sequência de nutrição de longo prazo (mensal)
```

**Exemplo de mensagem (D+7, CTO Saúde, não confirmou reunião):**

> **Assunto:** O Hospital São Lucas quase perdeu 40.000 prontuários. O que os salvou foi isso.
>
> Amanda,
>
> Em 2023, um hospital de porte similar ao Saúde Total foi alvo de ransomware. O ataque foi detectado 14 horas depois de iniciado — tarde demais para conter o dano.
>
> O Hospital São Lucas (caso documentado, disponível para você) usou a Vigil.AI para detectar o mesmo padrão de movimento lateral em 4 minutos. Sem impacto operacional.
>
> Para um hospital com prontuário eletrônico de 120.000 pacientes ativos, os dados da LGPD mostram que uma violação custa em média R$1.4M em multas, notificação e recuperação.
>
> Posso te mostrar em 30 minutos como o monitoramento contínuo funcionaria no contexto do Saúde Total?
>
> [Ver horários disponíveis →] (Calendly link)
>
> Rafael Costa | Especialista Vigil.AI | +55 11 9xxxx-xxxx

---

## 5. Estratégia de Dados e Personalização

### Coleta de Dados

**Formulário de inscrição (consentimento explícito LGPD):**
- Dados obrigatórios: nome, email, empresa, cargo
- Dados opcionais: telefone, LinkedIn, sessões de interesse, acompanhante
- Consentimento explícito via checkbox com link para Política de Privacidade

**Enriquecimento (dados públicos apenas):**
- DuckDuckGo search: `[empresa] tamanho funcionários setor` + `[empresa] cibersegurança LGPD`
- Claude extrai e estrutura: porte, setor, tecnologias, sinais de interesse em segurança
- **Nenhuma API paga de enriquecimento** — apenas dados publicamente disponíveis

### Como o Enriquecimento Funciona

```
1. Lead registra: "Paulo Ferreira, Metalúrgica ABC, Diretor de TI"
                        ↓
2. Agent.enrich_lead("lead_id")
                        ↓
3. search_web("Metalúrgica ABC tamanho funcionários São Paulo")
   → Result: "600 funcionários, Guarulhos, setor siderúrgico"
                        ↓
4. search_web("Metalúrgica ABC LGPD ISO 27001 segurança")
   → Result: "automação industrial, interesse em ISO 27001"
                        ↓
5. Claude estrutura:
   company_size: "mid-market"
   industry: "manufatura"
   job_seniority: "director"
   enrichment_data: {
     technologies: ["SAP ERP", "Siemens SCADA"],
     likely_challenges: ["OT/IT security", "SCADA vulnerabilities"],
     personalization_angles: ["Segurança OT/IT integrada"]
   }
                        ↓
6. update_lead_enrichment() → salva no banco
                        ↓
7. send_email() com mensagem personalizada:
   "Paulo, sei que a convergência OT/IT na manufatura cria novos
    vetores — PLCs e SCADA são alvos que sistemas legados de segurança
    não cobrem bem. No workshop das 13h30, vamos mapear exatamente..."
```

### Conformidade LGPD

| Princípio | Implementação |
|-----------|--------------|
| **Finalidade** | Dados usados exclusivamente para engajamento com o evento e follow-up comercial relacionado |
| **Consentimento** | Checkbox explícito no formulário com link para Política de Privacidade |
| **Minimização** | Coletamos apenas o necessário; telefone e LinkedIn são opcionais |
| **Transparência** | Footer de todo email informa sobre uso dos dados e como solicitar exclusão |
| **Acesso/Exclusão** | Endpoint `DELETE /api/leads/{id}` disponível via API (a integrar com unsubscribe link) |
| **Enriquecimento** | Apenas dados **públicos** — sem compra de dados ou scraping de perfis privados |
| **Retenção** | Dados mantidos por 24 meses pós-evento (lead quente) ou 6 meses (lead frio) |

---

## 6. Decisões Estratégicas e Racional

### Decisão 1: Canal Email (não WhatsApp) como primário

**Análise:** Para um público de CISOs e CTOs de empresas 200+, email é o canal profissional de confiança. WhatsApp tem taxa de abertura maior (~90%) mas gera atrito em primeiro contato B2B de alto nível — especialmente em segurança, onde esses executivos são treinados para desconfiar de comunicações inesperadas.

**Alternativa considerada:** WhatsApp Business via Twilio como primário.
**Por que descartei:** Risco de opt-out imediato de leads qualificados. Email permite rastreamento rico (pixel de abertura, UTM em links) e está previsto na política de comunicação de praticamente todas as empresas grandes.

**WhatsApp fica como canal secundário** para: lembrete D-1 (urgência alta) e follow-up D+3 se email não foi aberto.

**Referência de mercado:** Pesquisa da Demand Gen Report (2023) aponta que 76% dos compradores B2B de soluções de segurança preferem email como canal inicial de contato versus 18% que preferem mensagem direta. O padrão de "email first, escalate to personal channels" é adotado por Salesforce, HubSpot e as principais plataformas de Account-Based Marketing (ABM).

### Decisão 2: Enriquecimento com busca web (não API paga)

**Análise:** APIs como Clay, Apollo ou Clearbit custam US$0.02-0.10 por lead. Para 120 leads, o custo é irrisório. Mas para um MVP, a abordagem de DuckDuckGo + LLM demonstra o padrão do agente sem dependência de crédito/faturamento externo.

**Limitação honesta:** Qualidade do enriquecimento é inferior a Clay/Apollo (que têm bases de dados proprietárias com 200M+ de perfis). Em produção, migraria para Clearbit Enrichment API (US$0.04/lead) com fallback para web search. Para este desafio, o objetivo é demonstrar o **padrão de raciocínio** do agente, não a completude dos dados.

**Referência de mercado:** O framework de enriquecimento progressivo ("enrich on demand, not in bulk") é descrito no playbook da Clearbit e adotado por startups B2B que usam o padrão: registrar primeiro, enriquecer quando o lead acessa conteúdo de valor.

### Decisão 3: SDK nativo (OpenAI-compatible) vs LangChain/CrewAI

**Análise:** LangChain adiciona ~5MB de dependências, uma curva de debugging difícil e abstrações que frequentemente "vazam" em produção. Para um agente com tool set bem definido e fluxo linear, o cliente OpenAI-compatible com loop manual de tool use é mais simples, mais rápido e mais transparente.

**Caso para LangChain/CrewAI:** Se houvesse múltiplos agentes especializados cooperando (ex: Agente de Enriquecimento + Agente de Copy + Agente de Scheduling independentes), CrewAI seria a escolha certa. Para um agente único com 8 tools, loop manual vence em simplicidade.

**Referências:** 
- Padrão "Agentic Loop" descrito na documentação Anthropic (Building Effective Agents, 2024)
- Artigo "Why we don't use LangChain" — Recurrent AI (2024): overhead de abstração supera benefícios para agentes especializados
- Framework ReAct (Yao et al., 2022) — fundamenta o padrão de raciocínio + ação que o agente implementa

---

## 7. Plano de Execução — Primeiros 5 Dias

### Dia 1: Infraestrutura + Banco de Dados

**Manhã:**
- Provisionar PostgreSQL (Railway.app ou Render — free tier, deploy em 5 min)
- Rodar `docker compose up` localmente para validar schema
- Garantir que `create_tables()` funciona e o evento seed é criado

**Tarde:**
- Configurar `ANTHROPIC_API_KEY` e testar primeiro `agent.chat()`
- Validar loop de tool use com uma chamada manual ao `process_new_lead`
- Deploy básico do backend (Railway ou Render)

**Entregável D1:** Backend funcional, banco criado, agente respondendo localmente.

### Dia 2: Captação + Enriquecimento

**Manhã:**
- Validar o formulário de inscrição end-to-end (landing page → banco)
- Testar o fluxo completo de `process_new_lead` com uma lead real

**Tarde:**
- Ajustar prompts de enriquecimento baseado nos resultados reais do DuckDuckGo
- Validar que `enrichment_data` está sendo salvo corretamente
- Configurar Resend (conta gratuita, domínio verificado)

**Entregável D2:** Lead se inscreve, é enriquecido, recebe email de boas-vindas.

### Dia 3: Régua Pré-Evento

**Manhã:**
- Implementar e testar `run_communication_sequence(phase="pre_event", step=2)` (D-7)
- Validar personalização por setor e senioridade
- Testar condição "não abriu email anterior"

**Tarde:**
- Configurar APScheduler para D-7, D-3, D-1
- Testar `process_pending_actions()` em batch
- Seed do banco com 5-10 leads demo para validar dashboard

**Entregável D3:** Régua pré-evento funcionando em sequência real.

### Dia 4: Follow-up Pós-Evento + Dashboard

**Manhã:**
- Implementar `run_communication_sequence(phase="post_event", step=1-4)`
- Testar variação "não compareceu" vs "compareceu"
- Validar personalização com case study por setor

**Tarde:**
- Dashboard HTML completo com dados reais do banco
- Testar simulação de demo por persona
- Ajustar queries do dashboard para performance

**Entregável D4:** Régua pós-evento + dashboard funcional.

### Dia 5: Hardening + Documentação

**Manhã:**
- Testar cenários de edge case: lead com email inválido, sem enriquecimento, acompanhante
- Adicionar error handling em todos os flows do agente
- Seed completo com 8 personas demo

**Tarde:**
- Finalizar README com instruções de acesso para equipe Pareto
- Deploy final em produção (Railway/Render)
- Gravar vídeo de 5 min demonstrando o fluxo completo

**Entregável D5:** Sistema em produção, documentação completa, link compartilhado.

---

## 8. Escala para 10 Eventos Simultâneos

*"O Vigil Summit foi um sucesso. Queremos replicar para 10 eventos regionais simultâneos, cada um com perfis distintos."*

### Mudanças na Arquitetura

**1. Multi-tenancy por evento:**
```sql
-- Adicionar event_id em todas as queries; leads ficam isolados por evento
-- O schema já suporta isso (lead → registration → event)
-- Mudança: passar event_context no system prompt do agente
```

**2. Especialização por vertical:**
```python
# Ao invés de um único system prompt, usar prompts parametrizados
class VigilAgent:
    def __init__(self, db, email_service, event_context: EventContext):
        self.system_prompt = build_system_prompt(
            event=event_context.name,
            sector=event_context.primary_sector,      # "financeiro"
            region=event_context.region,              # "Rio de Janeiro"
            date=event_context.date,
            target_personas=event_context.personas     # ["CISO", "CTO"]
        )
```

**3. Queue assíncrona:**
Para 10 eventos × 120 leads × 5 comunicações = 6.000 mensagens, precisamos de fila:
- **Celery + Redis** para processamento assíncrono de tasks
- Rate limiting por evento (evitar picos simultâneos)
- Worker pool escalável

**4. Templates versionados:**
```yaml
# configs/events/vigil_summit_financeiro.yaml
event_id: vigil-sp-financeiro-2026
sector: financeiro
key_pains: ["LGPD", "BACEN compliance", "Open Finance"]
case_studies: ["banco_inter", "itau_modernization"]
session_highlights: ["painel_bacen", "open_finance_security"]
```

**5. Observabilidade:**
- Prometheus + Grafana para métricas de delivery, abertura, conversão por evento
- Alertas quando taxa de abertura < 15% ou bounce rate > 5%

**Sem reescrever o agente:** O agente core (`VigilAgent`) permanece igual. A especialização vem de:
- System prompt parametrizado (via `event_context`)
- Templates de case study por setor (arquivos YAML)
- Queue de workers (Celery) ao invés de `BackgroundTasks` do FastAPI

---

## 9. Setup Local

### Pré-requisitos

| Dependência | Obrigatório | Onde obter |
|---|---|---|
| Python 3.11+ | Sim | python.org |
| Chave Groq | Sim (agente) | [console.groq.com](https://console.groq.com) → API Keys — **gratuito** |
| Chave Resend | Não | [resend.com](https://resend.com) — sem ela, emails ficam no console |
| Docker + Compose | Opcional | Para deploy com PostgreSQL |

### Opção A — Local (mais rápido, recomendado para teste)

```bash
# 1. Clonar
git clone <repo>
cd vigil-summit-agent

# 2. Configurar variáveis de ambiente
cp .env.example .env
# Abra .env e preencha:
#   LLM_API_KEY=gsk_...   ← chave Groq (obrigatório)
#   RESEND_API_KEY=re_... ← opcional (sem ela emails aparecem no console)

# 3. Instalar dependências
cd backend
pip install -r requirements.txt

# 4. Subir o servidor
python3 -m uvicorn app.main:app --reload --port 8000
# ⚠️  Use python3 -m uvicorn (não apenas uvicorn)

# 5. Popular com dados demo (outra aba do terminal, raiz do projeto)
cd vigil-summit-agent
python3 scripts/seed_demo_data.py

# 6. Acessar
# http://localhost:8000           Landing page (inscrição)
# http://localhost:8000/dashboard Dashboard (senha: vigil2026)
# http://localhost:8000/docs      Swagger UI (todos os endpoints)
```

### Opção B — Docker Compose (PostgreSQL)

```bash
git clone <repo>
cd vigil-summit-agent
cp .env.example .env
# Preencher LLM_API_KEY no .env

docker compose up -d
# Aguardar ~30s para o banco inicializar

# Seed de dados demo
docker compose exec api python3 /app/../scripts/seed_demo_data.py

# http://localhost:8000
```

### Verificação rápida (após subir)

```bash
# Saúde da API
curl http://localhost:8000/health

# Inscrever um lead
curl -X POST http://localhost:8000/api/leads/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Ana Lima","email":"ana@empresa.com","company":"TechCorp","role":"CISO"}'

# Simular persona completa (CISO Bancário)
curl -X POST "http://localhost:8000/api/agent/demo/simulate?persona=ciso_banking"

# Chat com o agente
curl -X POST http://localhost:8000/api/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Quais leads ainda não confirmaram presença?"}'

# Dashboard (protegido por senha)
curl http://localhost:8000/api/dashboard/stats \
  -H "X-Dashboard-Password: vigil2026"
```

---

## 10. Estrutura do Projeto

```
vigil-summit-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app + lifespan
│   │   ├── config.py            # Settings via pydantic-settings
│   │   ├── database.py          # SQLAlchemy async engine
│   │   ├── models.py            # ORM models (Lead, Event, Communication...)
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   ├── api/
│   │   │   ├── leads.py         # Registro, confirmação, check-in
│   │   │   ├── agent.py         # Chat, demo, enriquecimento manual
│   │   │   └── dashboard.py     # Stats, funil, logs, tracking pixel
│   │   ├── agent/
│   │   │   ├── agent.py         # VigilAgent (loop de tool use)
│   │   │   ├── tools.py         # 8 ferramentas (search, email, DB...)
│   │   │   └── prompts.py       # System prompt + prompts de tarefa
│   │   └── services/
│   │       ├── email_service.py # Resend integration
│   │       └── scheduler_service.py  # APScheduler jobs
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── landing.html             # Landing page de inscrição
│   └── dashboard.html           # Painel de monitoramento
├── scripts/
│   └── seed_demo_data.py        # Popula banco com 8 leads demo
├── docker-compose.yml
├── .env.example
└── README.md                    # Este documento
```

---

## 11. Schema do Banco de Dados

O banco usa SQLite em desenvolvimento e PostgreSQL em Docker. Todas as tabelas são criadas automaticamente via SQLAlchemy ORM.

### Tabelas principais

**`leads`** — Perfil completo do lead
| Campo | Tipo | Descrição |
|---|---|---|
| `id` | UUID (PK) | Identificador único |
| `email` | VARCHAR (unique) | Email do lead |
| `name` | VARCHAR | Nome completo |
| `company` | VARCHAR | Empresa |
| `role` | VARCHAR | Cargo informado |
| `phone` | VARCHAR | Telefone (opcional) |
| `linkedin_url` | VARCHAR | Perfil LinkedIn (opcional) |
| `status` | ENUM | `registered → enriched → confirmed → attended → follow_up → meeting_scheduled → converted` |
| `funnel_stage` | ENUM | `captacao → enriquecimento → engajamento → follow_up → conversao` |
| `company_size` | VARCHAR | `startup / smb / mid-market / enterprise` |
| `industry` | VARCHAR | Setor (financeiro, saúde, manufatura...) |
| `job_seniority` | VARCHAR | `c-level / director / manager / analyst` |
| `enrichment_summary` | TEXT | Parágrafo gerado pelo agente para personalização |
| `enrichment_data` | JSONB | Dados estruturados: tecnologias, desafios, ângulos |
| `engagement_score` | INTEGER | 0–100, calculado por abertura/clique/resposta |
| `emails_opened` | INTEGER | Contador de emails abertos |
| `registered_at` | TIMESTAMP | Data de inscrição |
| `enriched_at` | TIMESTAMP | Data do enriquecimento |

**`communications`** — Histórico de emails enviados
| Campo | Tipo | Descrição |
|---|---|---|
| `id` | UUID (PK) | |
| `lead_id` | UUID (FK) | Referência ao lead |
| `channel` | VARCHAR | `email / whatsapp` |
| `subject` | VARCHAR | Assunto do email |
| `body` | TEXT | Corpo completo |
| `status` | ENUM | `sent / opened / clicked / bounced / failed` |
| `message_type` | VARCHAR | `welcome / confirmation_reminder / content_teaser / follow_up_1...` |
| `sequence_step` | INTEGER | Step da régua (1–5) |
| `sequence_phase` | VARCHAR | `pre_event / post_event` |
| `sent_at` | TIMESTAMP | |
| `opened_at` | TIMESTAMP | Rastreado via pixel |

**`agent_logs`** — Auditoria de todas as ações do agente
| Campo | Tipo | Descrição |
|---|---|---|
| `id` | UUID (PK) | |
| `lead_id` | UUID (FK, nullable) | Lead relacionado (null = ação batch) |
| `action` | VARCHAR | `new_lead_processing / enrichment / pre_event_step_1...` |
| `tool_calls` | JSONB | Lista de ferramentas chamadas + inputs + outputs |
| `tokens_used` | INTEGER | Tokens consumidos na chamada |
| `created_at` | TIMESTAMP | |

**`scheduled_communications`** — Fila de envios futuros do scheduler
| Campo | Tipo | Descrição |
|---|---|---|
| `id` | UUID (PK) | |
| `lead_id` | UUID (FK) | |
| `scheduled_for` | TIMESTAMP | Quando deve ser enviado |
| `message_type` | VARCHAR | Tipo da mensagem |
| `status` | ENUM | `pending / processing / done / failed` |

---

## 12. Dashboard — KPIs Monitorados

O painel em `/dashboard` (senha: `vigil2026`) exibe em tempo real:

### Aba Overview
| KPI | Descrição |
|---|---|
| **Total de leads** | Inscritos acumulados |
| **Taxa de confirmação** | `confirmados / total` |
| **Taxa de comparecimento** | `presentes / confirmados` (meta: >70%) |
| **Reuniões agendadas** | Leads com `status = meeting_scheduled` |
| **Taxa de abertura de email** | `emails_opened / emails_sent` |
| **Funil visual** | Captação → Enriquecimento → Engajamento → Follow-up → Conversão |
| **Breakdown por setor** | Financeiro / Saúde / Manufatura / Governo / Outros |
| **Countdown** | Dias restantes para o evento |

### Aba Leads
- Tabela com busca por nome/email/empresa
- Filtro por status e estágio do funil
- Indicador de engagement score por lead

### Aba Agente IA
- Chat interativo direto com o agente
- Botões de demo por persona (CISO Banking, CTO Saúde, etc.)
- Log de todas as ações do agente em tempo real

### Aba Comunicações
- Timeline de 7 dias com emails enviados
- Status de abertura por comunicação
- Histórico completo por lead

---

*Desenvolvido como resposta ao Desafio Técnico AI Engineer — Pareto × Vigil.AI*
*Stack: Llama-4-Scout via Groq · FastAPI · SQLite/PostgreSQL · Resend · APScheduler · Docker*
