# Agentic AI Platform

Production-ready LangGraph agent framework with OTel, DI, guardrails, multi-agent, MCP and cost management.

## 🚀 Quick Start (Local Environment)

We recommend using **Docker Compose** to spin up the entire stack (API, Redis, Postgres).

### 1. Requirements
- Docker & Docker Compose
- (Optional) [Ollama](https://ollama.ai/) running locally for LLM inference.

### 2. Startup
```bash
# Build and start the services
docker-compose up --build -d
```

The API will be available at `http://localhost:8000`.

---

## 🛠️ Usage Examples

### 1. Run Agent execution
Start a multi-agent session with a supervisor and workers.

**Input Request:**
```bash
curl -X POST http://localhost:8000/v1/agent/run \
-H "Content-Type: application/json" \
-d '{
  "message": "Quem foi Alan Turing?",
  "session_id": "session-123"
}'
```

**Output Response:**
```json
{
  "content": "[researcher]: Alan Turing foi um matemático e criptoanalista britânico...",
  "messages": [
    {"role": "user", "content": "Quem foi Alan Turing?"},
    {"role": "assistant", "content": "[researcher]: Alan Turing foi um matemático..."}
  ],
  "session_id": "session-123"
}
```

### 2. Control Plane (MCP)
Manage Model Context Protocol (MCP) servers at runtime.

```bash
# List tools from all servers
curl http://localhost:8000/v1/control/mcp

# Connect to a new MCP server
curl -X POST http://localhost:8000/v1/control/mcp/connect \
-H "Content-Type: application/json" \
-d '{
  "name": "google-search",
  "command": "npx",
  "args": ["-y", "@modelcontextprotocol/server-google-search"]
}'
```

---

## 🧪 Testing

### Running Tests
We use `pytest` for unit testing.

```bash
# Run tests locally
python3 -m pytest tests/unit

# Run tests with OTel/Langfuse reporting
# (Requires OTEL_EXPORTER_OTLP_ENDPOINT set)
python3 -m pytest tests/integration
```

### 📖 Detailed Scenarios
For a deep dive into PII protection, Budgeting, and Multi-Agent flows, see:
👉 [Testing Scenarios Guide (docs/testing_scenarios.md)](docs/testing_scenarios.md)

---

## 🔍 Observability & Evaluation

For more advanced platform features, we provide dedicated guides on self-hosting your own monitoring and evaluation stack:

- 📊 [Self-hosting Langfuse (Observability)](docs/observability_stack.md)
- 🧪 [Self-hosting Promptfoo (Evaluation)](docs/evaluation_stack.md)
- 🛠️ [Guia do Exemplo: Agente de Suporte](docs/support_agent_example.md)

---

## 🏗️ Architecture
- **DI Engine**: `dependency-injector`
- **Orchestration**: `LangGraph` (Supervisor pattern)
- **Guardrails**: `Microsoft Presidio` + custom deterministic rules.
- **Observability**: `OpenTelemetry` + `Langfuse`.
- **Resilience**: `Tenacity` (Retries) + `Circuit Breaker`.

---

## 📦 Installation (No Docker)
We recommend using [uv](https://github.com/astral-sh/uv).

```bash
uv pip install -e .[dev,eval]
```