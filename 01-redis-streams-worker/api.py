import uuid
import redis.asyncio as redis
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Redis Streams Job Producer")
r = redis.from_url("redis://localhost:6379", decode_responses=True)

STREAM_KEY = "jobs"


class JobRequest(BaseModel):
    task: str
    payload: str
    should_fail: bool = False  # Set True to test retries + DLQ


@app.post("/jobs")
async def enqueue_job(job: JobRequest):
    job_id = str(uuid.uuid4())[:8]
    entry_id = await r.xadd(
        STREAM_KEY,
        {
            "job_id": job_id,
            "task": job.task,
            "payload": job.payload,
            "should_fail": str(job.should_fail).lower(),
        },
    )
    return {"status": "queued", "job_id": job_id, "stream_id": entry_id}
