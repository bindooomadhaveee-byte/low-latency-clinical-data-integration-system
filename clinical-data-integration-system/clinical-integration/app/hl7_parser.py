"""Minimal HL7 v2 (ORU^R01) parser. Segments split by \\r or \\n, fields by |, components by ^."""
from datetime import datetime
from typing import List
from .models import Observation


class Hl7Error(ValueError):
    pass


def _ts(raw: str) -> datetime:
    raw = raw.strip()
    for fmt, n in (("%Y%m%d%H%M%S", 14), ("%Y%m%d%H%M", 12), ("%Y%m%d", 8)):
        if len(raw) >= n:
            try:
                return datetime.strptime(raw[:n], fmt)
            except ValueError:
                continue
    raise Hl7Error(f"Bad HL7 timestamp: {raw!r}")


def parse_oru(message: str) -> List[Observation]:
    segments = [s for s in message.replace("\r", "\n").split("\n") if s.strip()]
    if not segments or not segments[0].startswith("MSH"):
        raise Hl7Error("Message must start with MSH")

    patient_id = None
    out: List[Observation] = []
    for seg in segments:
        f = seg.split("|")
        if f[0] == "PID":
            patient_id = f[3].split("^")[0]
        elif f[0] == "OBX":
            if patient_id is None:
                raise Hl7Error("OBX before PID")
            code_parts = f[3].split("^")
            try:
                value = float(f[5]) if f[5] else None
            except ValueError:
                value = None  # non-numeric result; skipped in this base version
            out.append(Observation(
                patient_id=patient_id,
                code=code_parts[0],
                display=code_parts[1] if len(code_parts) > 1 else code_parts[0],
                value=value,
                unit=f[6] if len(f) > 6 and f[6] else None,
                observed_at=_ts(f[14]) if len(f) > 14 and f[14] else datetime.utcnow(),
                source="hl7v2",
            ))
    if not out:
        raise Hl7Error("No OBX segments found")
    return out
