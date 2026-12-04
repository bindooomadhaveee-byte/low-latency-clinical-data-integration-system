from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class Observation(BaseModel):
    """Canonical (normalized) internal representation of a clinical observation."""
    patient_id: str
    code: str                      # e.g. LOINC code
    display: str
    value: Optional[float] = None
    unit: Optional[str] = None
    observed_at: datetime
    source: str                    # "hl7v2" | "fhir"


class FhirObservationIn(BaseModel):
    """Minimal FHIR R4 Observation subset."""
    resourceType: str = "Observation"
    subject: dict
    code: dict
    valueQuantity: Optional[dict] = None
    effectiveDateTime: str


class Hl7In(BaseModel):
    message: str
