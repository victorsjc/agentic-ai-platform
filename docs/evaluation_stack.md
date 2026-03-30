# Evaluation Stack (Self-Hosting Promptfoo)

This guide explains how to set up **Promptfoo** locally to automate agent evaluations and visualize results.

## 1. Setup Promptfoo Server
The server allows you to persist evaluation results and view them in a web UI.

### Docker Compose Configuration
Add this to your `docker-compose-obs.yml` or a new `docker-compose-eval.yml`:

```yaml
services:
  promptfoo:
    image: ghcr.io/promptfoo/promptfoo:latest
    container_name: promptfoo_server
    ports:
      - "3001:3000"
    volumes:
      - ./promptfoo_data:/home/promptfoo/.promptfoo
    restart: always
```

Run it:
```bash
docker-compose -f docker-compose-eval.yml up -d
```
The UI will be available at `http://localhost:3001`.

## 2. Running Evaluations
To run evaluations and send results to your local server:

1.  **Configure the CLI**: 
    Set the environment variable to point to your local instance:
    ```bash
    export PROMPTFOO_REMOTE_API_BASE_URL=http://localhost:3001
    ```

2.  **Execute Eval**:
    Run your evaluation using the platform's configuration:
    ```bash
    promptfoo eval --share
    ```
    The `--share` flag uploads the results to your local server instead of the cloud.

## 3. Visualizing Results
After running the command above, open `http://localhost:3001` in your browser. You will find a detailed table with:
- Model comparisons.
- Pass/Fail rates based on your assertions (assertions are defined in `promptfooconfig.yaml`).
- Average latency and cost per iteration.

---

### Tips for Promptfoo Integration
- **Persistency**: Ensure the `./promptfoo_data` directory exists to avoid losing data on restart.
- **CI/CD**: You can run `promptfoo eval` in your CI pipeline and have it upload results to a central internal Promptfoo instance.
- **Custom Providers**: Our platform can be used as a custom provider by pointing promptfoo to our `/v1/agent/run` endpoint.
