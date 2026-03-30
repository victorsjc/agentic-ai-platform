# Customer Support Agent — Example Scenarios

This document detail how to run and verify the Customer Support multi-agent workflow. This example demonstrates dynamic profiles, RAG integration, and an output review cycle.

## 1. Environment Setup

Ensure you have your LLM provider configured (default is Ollama/llama3.2).

```bash
# Example configuration via environment variables
export LITELLM_MODEL=ollama/llama3.2
export LITELLM_BASE_URL=http://localhost:11434
```

## 2. API Endpoint
**POST** `http://localhost:8000/v1/support/run`

---

## 3. Scenario: Technical Support (Hardware/Network)
**Task**: Resolve a connectivity issue.

**Request Body:**
```json
{
  "id": "TKT-TECH-001",
  "user_id": "user-1",
  "subject": "Wi-Fi intermitente",
  "description": "Meu laptop desconecta a cada 10 minutos. Já reiniciei o sistema."
}
```

**Expected Behavior**:
1.  **Orchestrator** selects the `technical` profile.
2.  **SupportWorker** loads `network_diag` and `network_kb` tools.
3.  **SupportWorker** performs a RAG search and generates a diagnostic plan.
4.  **Reviewer** approves the response.

---

## 4. Scenario: Financial Support (Billing)
**Task**: Inquire about an invoice.

**Request Body:**
```json
{
  "id": "TKT-FIN-001",
  "user_id": "user-2",
  "subject": "Fatura duplicada",
  "description": "Recebi duas cobranças no meu cartão esse mês. Pode verificar?"
}
```

**Expected Behavior**:
1.  **Orchestrator** selects the `financial` profile.
2.  **SupportWorker** uses `invoice_lookup` tool.
3.  **SupportWorker** provides a path for refund and verification.

---

## 5. Scenario: Response Review & Cycle
**Task**: Verify the self-correction mechanism.

If the **Worker** generates a poor response (e.g., missing empathy or technically incorrect), the **Reviewer** node will provide feedback and route the state back to the **Worker** for a second attempt.

### Implementation Detail
- The routing logic is defined in `graph.py` via `add_conditional_edges`.
- Current threshold for approval is managed by the Reviewer LLM prompt.

---

## 6. Project Files
- `app/examples/support/models.py`: Pydantic schemas.
- `app/examples/support/config.json`: Dynamic profile definitions (JSON-driven).
- `app/examples/support/kb.py`: RAG search tools.
- `app/examples/support/agents.py`: Orchestrator, Worker, and Reviewer logic.
- `app/examples/support/graph.py`: The LangGraph state machine.
- `app/api/routers/support.py`: FastAPI endpoint.
