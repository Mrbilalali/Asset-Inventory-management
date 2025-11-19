import hashlib
import datetime

def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def now_utc_str():
    return datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")