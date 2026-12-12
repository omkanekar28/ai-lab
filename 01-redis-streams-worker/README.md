# Redis Streams Worker

A minimal job queue demo using Redis Streams consumer groups (`jobs` / `workers`), automatic pending-entry reclamation (`XCLAIM`), retries, and a dead-letter queue (`jobs:dlq`).

## Project Structure

- `docker-compose.yml` — Redis 7 (`redis:7-alpine`) on port `6379`
- `api.py` — FastAPI producer exposing `POST /jobs` to enqueue jobs onto the `jobs` stream
- `worker.py` — Async consumer-group worker that processes jobs, reclaims idle pending entries (> 3s), retries up to `MAX_RETRIES` (3), and routes exhausted jobs to `jobs:dlq`
- `requirements.txt` — Python dependencies
- `redis_notes.txt` — Notes on Redis Streams concepts and commands

## Setup & Usage

1. **Start Redis:**
   ```bash
   docker compose up -d
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Start one or more workers:**
   ```bash
   python worker.py worker-1
   ```
   *(Optional consumer name argument defaults to `worker-<pid>`.)*

4. **Start the producer API:**
   ```bash
   uvicorn api:app --reload
   ```

5. **Enqueue jobs:**
   - Normal job:
     ```bash
     curl -X POST http://localhost:8000/jobs \
       -H "Content-Type: application/json" \
       -d '{"task": "summarize", "payload": "doc-123"}'
     ```
   - Failing job (tests retries and routing to `jobs:dlq`):
     ```bash
     curl -X POST http://localhost:8000/jobs \
       -H "Content-Type: application/json" \
       -d '{"task": "summarize", "payload": "doc-456", "should_fail": true}'
     ```
