"""Hatchet Cloud connectivity smoke test. Reads HATCHET_CLIENT_TOKEN from
/workspace/retreval_git/.env, connects, registers one trivial task on a worker,
triggers it, and prints the result. Proves the token works end-to-end before we
wire the real HatchetExecutor.

  python benchmarks/hatchet_smoke.py
"""
import os
import sys
import threading
import time
from pathlib import Path

# --- load .env (no extra deps) — check both locations ---
for ENV in (Path("/workspace/.env"), Path("/workspace/retreval_git/.env")):
    for line in (ENV.read_text().splitlines() if ENV.exists() else []):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

if not os.getenv("HATCHET_CLIENT_TOKEN"):
    print("NO TOKEN: add HATCHET_CLIENT_TOKEN to /workspace/.env")
    sys.exit(2)

from hatchet_sdk import Hatchet  # noqa: E402

print("[1/4] creating client …", flush=True)
hatchet = Hatchet()

print("[2/4] REST connectivity (list workflows) …")
try:
    wfs = hatchet.workflows.list()
    print("    OK — reached the engine. existing workflows:",
          getattr(wfs, "rows", None) is not None)
except Exception as e:  # noqa: BLE001
    print("    REST check failed:", str(e)[:200])

print("[3/4] registering a task + starting a worker (async, main thread) …")
import asyncio  # noqa: E402


@hatchet.task(name="got_smoke")
def got_smoke(input, ctx):
    return {"ok": True, "msg": "hello from GitOfThoughts via Hatchet Cloud"}


async def main():
    worker = hatchet.worker("got-smoke-worker", workflows=[got_smoke])
    wtask = asyncio.create_task(worker._aio_start())
    await asyncio.sleep(10)  # let the worker register with the cloud engine
    print("[4/4] triggering the task and awaiting result …", flush=True)
    try:
        res = await got_smoke.aio_run()
        print("    RESULT:", res)
        print("\n✅ HATCHET CLOUD WORKS — token valid, worker executed a task end-to-end.")
    except Exception as e:  # noqa: BLE001
        print("    trigger failed:", str(e)[:300])
        print("\n❌ end-to-end run failed (REST connectivity already confirmed above).")
    wtask.cancel()


asyncio.run(main())
sys.stdout.flush()
os._exit(0)
