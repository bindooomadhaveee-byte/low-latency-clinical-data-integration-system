import os, tempfile, time
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.hl7_parser import parse_oru, Hl7Error

HL7 = ("MSH|^~\\&|LAB|HOSP|EHR|HOSP|20260101120000||ORU^R01|1|P|2.5\r"
       "PID|1||P9^^^HOSP||DOE^JANE\r"
       "OBX|1|NM|8867-4^Heart rate^LN||72|bpm|||||F|||20260101115900\r")


def test_parser():
    o = parse_oru(HL7)[0]
    assert (o.patient_id, o.code, o.value, o.unit) == ("P9", "8867-4", 72.0, "bpm")


def test_parser_rejects_bad():
    with pytest.raises(Hl7Error):
        parse_oru("garbage")


def test_end_to_end():
    with TestClient(app) as c:
        assert c.post("/ingest/hl7", json={"message": HL7}).status_code == 202
        c.post("/ingest/fhir", json={
            "subject": {"reference": "Patient/P9"},
            "code": {"coding": [{"code": "2708-6", "display": "SpO2"}]},
            "valueQuantity": {"value": 98, "unit": "%"},
            "effectiveDateTime": "2026-01-01T12:00:00Z"})
        time.sleep(0.2)
        r = c.get("/patients/P9/observations").json()
        assert len(r["observations"]) == 2
        assert c.get("/metrics").json()["processed"] >= 2
