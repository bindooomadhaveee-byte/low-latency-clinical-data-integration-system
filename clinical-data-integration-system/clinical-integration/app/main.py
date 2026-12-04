import asyncio
import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request

from .fhir_adapter import to_observation
from .hl7_parser import Hl7Error, parse_oru
from .models import FhirObservationIn, Hl7In
from .pipeline import Pipeline
from .store import Store

store = Store(os.getenv("DB_PATH", "clinical.db"))
pipeline = Pipeline(store)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await pipeline.start()
    yield
    await pipeline.stop()


app = FastAPI(title="Low-Latency Clinical Data Integration System", lifespan=lifespan)


@app.middleware("http")
async def timing(request: Request, call_next):
    t0 = time.perf_counter()
    resp = await call_next(request)
    resp.headers["X-Process-Time-ms"] = f"{(time.perf_counter() - t0) * 1000:.2f}"
    return resp


@app.post("/ingest/hl7", status_code=202)
async def ingest_hl7(body: Hl7In):
    try:
        obs = parse_oru(body.message)
    except Hl7Error as e:
        raise HTTPException(422, str(e))
    return await _enqueue(obs)


@app.post("/ingest/fhir", status_code=202)
async def ingest_fhir(body: FhirObservationIn):
    try:
        obs = [to_observation(body)]
    except ValueError as e:
        raise HTTPException(422, str(e))
    return await _enqueue(obs)


async def _enqueue(obs):
    try:
        await pipeline.submit(obs)
    except asyncio.QueueFull:
        raise HTTPException(503, "Ingestion queue full, retry later")
    return {"accepted": len(obs)}


@app.get("/patients/{patient_id}/observations")
async def observations(patient_id: str, limit: int = 100):
    return {"patient_id": patient_id, "observations": store.get_patient(patient_id, limit)}


@app.get("/metrics")
async def metrics():
    c = store.cache
    return {
        "queue_depth": pipeline.queue.qsize(),
        "processed": pipeline.processed,
        "last_batch_write_ms": round(pipeline.last_batch_latency_ms, 2),
        "cache_hits": c.hits, "cache_misses": c.misses,
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
