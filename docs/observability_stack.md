# Observability Stack (Self-Hosting Langfuse)

This guide explains how to set up a local, self-hosted instance of **Langfuse** for full tracing and observability of your agents.

## 1. Requirements
- Docker & Docker Compose
- 2GB+ RAM recommended

## 2. Docker Compose Setup

Create a file named `docker-compose-obs.yml` (or add to your existing one) with the following configuration:

```yaml
version: '3.8'

services:
  langfuse-db:
    image: postgres:16-alpine
    environment:
      - POSTGRES_USER=langfuse
      - POSTGRES_PASSWORD=langfuse
      - POSTGRES_DB=langfuse
    volumes:
      - langfuse_db_data:/var/lib/postgresql/data

  langfuse:
    image: langfuse/langfuse:latest
    ports:
      - "3030:3000"
    environment:
      - DATABASE_URL=postgresql://langfuse:langfuse@langfuse-db:5432/langfuse
      - NEXTAUTH_SECRET=mysecret
      - SALT=mysalt
      - NEXTAUTH_URL=http://localhost:3030
      - TELEMETRY_ENABLED=false
    depends_on:
      - langfuse-db

volumes:
  langfuse_db_data:
```

## 3. Deployment
Run the stack:
```bash
docker-compose -f docker-compose-obs.yml up -d
```

## 4. Integration with the Platform

Once Langfuse is running at `http://localhost:3030`:

1.  Access the UI and create a new **Project**.
2.  Go to **Settings** -> **API Keys** and generate credentials.
3.  Update your `app/.env` or Docker environment variables:

```env
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=http://localhost:3030
```

The platform's OTel bridge will automatically start sending traces to your local Langfuse instance.
