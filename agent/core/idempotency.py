from hashlib import sha256
import json


def key(run: str, lead: str, action: str, *fields: str) -> str:
    parts = json.dumps([run, lead, action, *fields], ensure_ascii=False, separators=(",", ":"))
    return sha256(parts.encode()).hexdigest()[:48]
