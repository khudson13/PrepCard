from typing import Dict, Any, List, Tuple

REQUIRED = {
    "lead_id": int,
    "lead_name": str,
    "company": str,
    "call_prep": str,
    "key_points": list,
    "risks": list,
    "next_steps": list,
    "email_draft": str,
    "citations": list,
}

def validate_output(payload: Dict[str, Any]) -> Tuple[bool, List[str]]:
    errs: List[str] = []
    if not isinstance(payload, dict):
        return False, ["Output is not an object"]
    for k, typ in REQUIRED.items():
        if k not in payload:
            errs.append(f"Missing {k}")
        else:
            if typ is list and not isinstance(payload[k], list):
                errs.append(f"{k} must be a list")
            if typ is not list and not isinstance(payload[k], typ):
                errs.append(f"{k} must be {typ.__name__}")
    return (len(errs) == 0), errs