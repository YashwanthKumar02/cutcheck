"""Each check is a function returning a list of Finding dicts:
{check, severity: error|warn|info, start_s, end_s, message, evidence}."""


def finding(check: str, severity: str, start_s: float, end_s: float, message: str, **evidence) -> dict:
    return {"check": check, "severity": severity, "start_s": round(start_s, 3), "end_s": round(end_s, 3),
            "message": message, "evidence": evidence}
