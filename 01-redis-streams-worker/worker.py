import os
import asyncio
import sys
import redis.asyncio as redis
from redis.exceptions import ResponseError

r = redis.from_url("redis://localhost:6379", decode_responses=True)

STREAM_KEY = "jobs"
DLQ_KEY = "jobs:dlq"
GROUP_NAME = "workers"
CONSUMER_NAME = sys.argv[1] if len(sys.argv) > 1 else f"worker-{os.getpid()}"
MAX_RETRIES = 3


async def init_group():
    try:
        await r.xgroup_create(STREAM_KEY, GROUP_NAME, id="0", mkstream=True)
        print(f"[{CONSUMER_NAME}] Created consumer group '{GROUP_NAME}'")
    except ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


async def process_entry(entry_id: str, fields: dict):
    print(f"[{CONSUMER_NAME}] Processing {entry_id} -> {fields}")
    await asyncio.sleep(0.5)  # Simulate work

    if fields.get("should_fail") == "true":
        raise RuntimeError(f"Simulated failure for job {fields.get('job_id')}")

    await r.xack(STREAM_KEY, GROUP_NAME, entry_id)
    print(f"[{CONSUMER_NAME}] XACK {entry_id} (Success)")


async def reclaim_and_retry():
    """Check pending entries idle > 3s; retry up to MAX_RETRIES, else route to DLQ."""
    pending = await r.xpending_range(STREAM_KEY, GROUP_NAME, min="-", max="+", count=10)
    for item in pending:
        entry_id = item["message_id"]

        # redis-py xpending_range returns time_since_delivered & times_delivered
        idle_ms = item.get("time_since_delivered", item.get("idle", 0))
        deliveries = item.get("times_delivered", item.get("deliveries", 1))

        if idle_ms < 3000:
            # A worker has picked this job up but hasn't called XACK yet
            continue

        if deliveries >= MAX_RETRIES:
            entries = await r.xrange(STREAM_KEY, min=entry_id, max=entry_id)
            fields = entries[0][1] if entries else {}
            await r.xadd(
                DLQ_KEY,
                {"original_id": entry_id, "reason": "max_retries_exceeded", **fields},
            )
            await r.xack(STREAM_KEY, GROUP_NAME, entry_id)
            print(f"[{CONSUMER_NAME}] Moved {entry_id} -> {DLQ_KEY} after {deliveries} attempts")
        else:
            claimed = await r.xclaim(
                STREAM_KEY, GROUP_NAME, CONSUMER_NAME, min_idle_time=3000, message_ids=[entry_id]
            )
            for cid, cfields in claimed:
                try:
                    await process_entry(cid, cfields)
                except Exception as err:
                    print(f"[{CONSUMER_NAME}] Retry #{deliveries + 1} failed for {cid}: {err}")


async def main():
    await init_group()
    print(f"[{CONSUMER_NAME}] Listening on '{STREAM_KEY}'...")
    while True:
        await reclaim_and_retry()

        resp = await r.xreadgroup(
            groupname=GROUP_NAME,
            consumername=CONSUMER_NAME,
            streams={STREAM_KEY: ">"},
            count=1,
            block=2000,
        )
        if not resp:
            continue

        for _, messages in resp:
            for entry_id, fields in messages:
                try:
                    await process_entry(entry_id, fields)
                except Exception as err:
                    print(f"[{CONSUMER_NAME}] Failed {entry_id} (left in PEL for retry): {err}")


if __name__ == "__main__":
    asyncio.run(main())
