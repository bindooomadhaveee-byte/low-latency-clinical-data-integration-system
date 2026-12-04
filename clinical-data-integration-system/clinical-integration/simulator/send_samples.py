"""Fire sample HL7 + FHIR messages at a running server and report latency.
Usage: python simulator/send_samples.py [count]"""
import sys, time, statistics, httpx

BASE = "http://127.0.0.1:8000"
HL7 = ("MSH|^~\\&|LAB|HOSP|EHR|HOSP|20260101120000||ORU^R01|MSG{n}|P|2.5\r"
       "PID|1||P{p}^^^HOSP||DOE^JOHN\r"
       "OBX|1|NM|8867-4^Heart rate^LN||{hr}|bpm|||||F|||20260101115900\r")
FHIR = {"resourceType": "Observation", "subject": {"reference": "Patient/P1"},
        "code": {"coding": [{"code": "2708-6", "display": "SpO2"}]},
        "valueQuantity": {"value": 97, "unit": "%"},
        "effectiveDateTime": "2026-01-01T12:00:00Z"}

n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
lat = []
with httpx.Client(base_url=BASE) as c:
    for i in range(n):
        t = time.perf_counter()
        c.post("/ingest/hl7", json={"message": HL7.format(n=i, p=i % 5, hr=60 + i % 40)})
        lat.append((time.perf_counter() - t) * 1000)
    c.post("/ingest/fhir", json=FHIR)
    time.sleep(0.3)
    print(c.get("/patients/P1/observations?limit=3").json())
    print(c.get("/metrics").json())
lat.sort()
print(f"ingest p50={statistics.median(lat):.2f}ms  p95={lat[max(0,int(n*0.95)-1)]:.2f}ms")
