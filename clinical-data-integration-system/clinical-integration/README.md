# Low-Latency Clinical Data Integration System (Base Project)

Ingests clinical data from multiple sources (HL7 v2 ORU messages, FHIR Observations),
normalizes it to one canonical model, persists it asynchronously, and serves
patient data through a cached, low-latency read path.

## Architecture
```
HL7 v2 --> /ingest/hl7 --+                       +--> SQLite (WAL, batched writes)
                          +--> normalize --> queue
FHIR   --> /ingest/fhir -+    (202 Accepted)     +--> cache invalidation
Client --> /patients/{id}/observations --> TTL cache --> SQLite on miss
```
Low-latency design choices:
- Ingest endpoints only parse + enqueue, returning `202` in ~1 ms.
- A background worker batches writes (100 rows or 20 ms) to reduce commits.
- SQLite WAL mode + composite index (patient_id, observed_at DESC).
- Read-through TTL cache, invalidated on write.
- Bounded queue gives backpressure (`503` when full).
- `X-Process-Time-ms` header on every response; `/metrics` for queue/cache stats.

## Run
```
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# Swagger docs: http://127.0.0.1:8000/docs
python simulator/send_samples.py 200     # latency demo (server must be running)
pytest                                    # tests
```
Docker: `docker build -t clinical-int . && docker run -p 8000:8000 clinical-int`

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| POST | /ingest/hl7 | `{"message": "<HL7 v2 ORU^R01>"}` |
| POST | /ingest/fhir | FHIR Observation JSON |
| GET | /patients/{id}/observations?limit=N | Latest observations |
| GET | /metrics, /health | Ops |

## Next steps
MLLP TCP listener, PostgreSQL/TimescaleDB, Redis cache, Kafka queue, OAuth2/SMART auth,
audit logging, PHI encryption, ADT messages, FHIR validation, dead-letter queue.

> Demo only. Real patient data requires HIPAA/GDPR-grade security work.
