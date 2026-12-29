"""Lightweight tamper-evident audit log: each entry's hash covers the previous entry's hash (hash chain)."""
import hashlib, json, datetime


class AuditLog:
    def __init__(self):
        self.entries = []

    @staticmethod
    def _hash(prev, time, event, detail):
        payload = json.dumps({"time": time, "event": event, "detail": detail}, sort_keys=True)
        return hashlib.sha256((prev + payload).encode()).hexdigest()

    def add(self, event, detail=""):
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        t = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.entries.append({"time": t, "event": event, "detail": detail, "prev_hash": prev,
                             "hash": self._hash(prev, t, event, detail)})

    def verify(self):
        prev = "GENESIS"
        for e in self.entries:
            if e["prev_hash"] != prev or e["hash"] != self._hash(prev, e["time"], e["event"], e["detail"]):
                return False
            prev = e["hash"]
        return True

    def head(self):
        return self.entries[-1]["hash"] if self.entries else "GENESIS"
