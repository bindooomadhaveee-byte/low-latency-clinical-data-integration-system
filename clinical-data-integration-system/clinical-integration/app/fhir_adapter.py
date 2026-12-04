from datetime import datetime
from .models import FhirObservationIn, Observation


def to_observation(r: FhirObservationIn) -> Observation:
    ref = r.subject.get("reference", "")
    patient_id = ref.split("/")[-1]
    if not patient_id:
        raise ValueError("subject.reference required (e.g. Patient/123)")
    coding = (r.code.get("coding") or [{}])[0]
    vq = r.valueQuantity or {}
    return Observation(
        patient_id=patient_id,
        code=coding.get("code", "unknown"),
        display=coding.get("display", r.code.get("text", "unknown")),
        value=vq.get("value"),
        unit=vq.get("unit"),
        observed_at=datetime.fromisoformat(r.effectiveDateTime.replace("Z", "+00:00")).replace(tzinfo=None),
        source="fhir",
    )
