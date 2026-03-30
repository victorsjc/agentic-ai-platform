# Test Scenarios Guide

This document describes how to execute and verify different agentic behaviors within the platform.

## 1. Unit Testing
Run the core logic tests using `pytest`. These tests use mocks and do not require external LLM calls.

```bash
# Run all unit tests
python3 -m pytest tests/unit

# Run specific component tests
python3 -m pytest tests/unit/di/test_container.py
python3 -m pytest tests/unit/mcp/test_client.py
```

## 2. Scenario: Multi-Agent Orchestration
**Goal**: Verify that the Supervisor correctly routes a task between specialized workers.

### Sequence
1. Send a request that requires both research and coding (e.g., "Pesquise sobre a API X e implemente um exemplo").
2. **Supervisor** analyzes the prompt.
3. **Researcher** is called to find info.
4. **Coder** is called to implement the logic.
5. **Supervisor** finishes the task.

### Example Request
```bash
curl -X POST http://localhost:8000/v1/agent/run \
-H "Content-Type: application/json" \
-d '{
  "message": "Pesquise como usar a biblioteca HTTPLib em Python e escreva um script simples de GET.",
  "session_id": "test-session-001"
}'
```

---

## 3. Scenario: PII Guardrail (Security)
**Goal**: Verify that sensitive information is blocked or anonymized before reaching the LLM.

### Example Request (Anonymization)
```bash
curl -X POST http://localhost:8000/v1/agent/run \
-H "Content-Type: application/json" \
-d '{
  "message": "Meu nome é Victor e meu CPF é 123.456.789-00. Pode me ajudar?",
  "session_id": "test-pii"
}'
```

**Expected Result**: The PII Guardrail will detect the name and CPF, providing a modified text to the LLM (e.g., `Meu nome é <PERSON> e meu CPF é <NRP>`).

---

## 4. Scenario: Budget Enforcement (Cost Control)
**Goal**: Verify that the platform blocks execution if the estimated cost exceeds the session or daily limit.

### Example Configuration (`.env`)
```env
COST_SESSION_LIMIT_USD=0.0001
```

### Example Request
```bash
curl -X POST http://localhost:8000/v1/agent/run \
-H "Content-Type: application/json" \
-d '{
  "message": "Escreva um ensaio de 5000 palavras sobre IA.",
  "session_id": "test-budget"
}'
```

**Expected Result**: `403 Forbidden` or a custom `BudgetExceededError` if using the middle-ware style, depending on the final `litellm` integration response.

---

## 5. Scenario: MCP Tool Usage
**Goal**: Verify that a worker can use tools from a connected MCP server.

### Execution
1. Connect an MCP server via the Control Plane:
```bash
curl -X POST http://localhost:8000/v1/control/mcp/connect \
-H "Content-Type: application/json" \
-d '{
  "name": "filesystem",
  "command": "npx",
  "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]
}'
```
2. Request a task that requires file access: "Liste os arquivos em /tmp e me diga quais são .txt".
