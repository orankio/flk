"""The ledger: an append-only, Merkle-logged record of where every memory came from.

Origin lives in columns, never inside the text, so content cannot change it. Degrees are computed when a
record is written and recomputed only for the descendants of a revocation. Checkpoints are authenticated with a
key kept outside the database; keep a copy of `head()` elsewhere to detect truncation or rollback.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import uuid
from dataclasses import dataclass

from . import merkle
from .attest import LEVELS, Receipt, Trust, canonical
from .lineage import Item
from .origins import FIRSTHAND, ORIGINS, POSTURES

_FIELDS = ("id", "kind", "text", "origin", "source", "event", "agent", "reliability", "posture", "groups", "at",
           "receipt")
_JOINED = ",".join(f"r.{f}" for f in _FIELDS) + ",d.degree,d.verified,d.status,d.outcome"


@dataclass(frozen=True)
class Record:
    id: str
    text: str
    origin: str
    source: str | None
    event: str
    agent: str
    reliability: float
    posture: str
    parents: tuple[str, ...]
    at: float
    groups: tuple[tuple[str, ...], ...] = ()
    kind: str = "memory"
    degree: float = 0.0
    verified: bool = False
    status: str = "live"          # live | stale | revoked
    outcome: str = "unknown"      # from the receipt: ok | error | unknown


class Ledger:
    def __init__(self, path: str = ":memory:", *, trust: Trust | None = None, isolation: str = "isolated",
                 key_file: str | None = None):
        if isolation not in LEVELS:
            raise ValueError("isolation must be none, local or isolated")
        self.trust, self.isolation = trust, isolation
        self.key = self._load_key(path, key_file)
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "flk" in tables:
            self.db.close()
            raise ValueError("this is a 2.0 ledger: run `flk migrate old.db new.db`")
        for statement in (
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
                "CREATE TABLE IF NOT EXISTS records (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, kind TEXT,"
                " text TEXT, origin TEXT, source TEXT, event TEXT, agent TEXT, reliability REAL, posture TEXT,"
                " groups TEXT, at REAL, receipt TEXT, leaf BLOB)",
                "CREATE TABLE IF NOT EXISTS edges (parent TEXT, child TEXT)",
                "CREATE INDEX IF NOT EXISTS edges_parent ON edges (parent)",
                "CREATE TABLE IF NOT EXISTS degrees (id TEXT PRIMARY KEY, degree REAL, verified INTEGER,"
                " status TEXT, outcome TEXT)",
                "CREATE TABLE IF NOT EXISTS nonces (nonce TEXT PRIMARY KEY)"):
            self.db.execute(statement)

    @staticmethod
    def _load_key(path: str, key_file: str | None) -> bytes:
        if path == ":memory:" and not key_file:
            return secrets.token_bytes(32)
        key_file = key_file or path + ".key"
        try:
            with open(key_file, "x", encoding="ascii") as handle:
                handle.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        for _ in range(100):  # another process may still be writing it
            with open(key_file, encoding="ascii") as handle:
                text = handle.read().strip()
            if len(text) == 64:
                return bytes.fromhex(text)
            time.sleep(0.01)
        raise ValueError("unreadable ledger key")

    # -- meta ----------------------------------------------------------------------------------
    def meta(self, key: str, default=None):
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_meta(self, key: str, value) -> None:
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))

    def _mac(self, size: int, root: str) -> str:
        return hmac.new(self.key, f"{size}:{root}".encode(), hashlib.sha256).hexdigest()

    def checkpoint(self) -> dict:
        return self.meta("checkpoint") or {"size": 0, "root": merkle.EMPTY.hex(), "mac": self._mac(0, merkle.EMPTY.hex())}

    def head(self) -> str:
        point = self.checkpoint()
        return f"{point['size']}:{point['root']}"

    # -- writing -------------------------------------------------------------------------------
    def add(self, text: str, origin: str, *, source: str | None = None, event: str | None = None,
            agent: str = "self", reliability: float = 1.0, posture: str = "asserted", parents: tuple = (),
            justifications=None, receipt: Receipt | None = None, at: float | None = None,
            kind: str = "memory") -> Record:
        self.db.execute("BEGIN IMMEDIATE")
        try:
            record = self._insert(text, origin, source=source, event=event, agent=agent, reliability=reliability,
                                  posture=posture, parents=parents, justifications=justifications,
                                  receipt=receipt, at=at, kind=kind)
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return record

    def _insert(self, text, origin, *, source, event, agent, reliability, posture, parents, justifications,
                receipt, at, kind) -> Record:
        if origin not in ORIGINS or posture not in POSTURES or not 0.0 <= reliability <= 1.0:
            raise ValueError("invalid origin, posture or reliability")
        ident_of = lambda p: p.id if isinstance(p, Record) else str(p)
        groups = [[ident_of(p) for p in group] for group in (justifications or ([parents] if parents else []))]
        if any(not group for group in groups):
            raise ValueError("a justification needs parents")
        ident, text = uuid.uuid4().hex, str(text)
        if receipt is not None and event is None:
            event = str(receipt.fields().get("event"))
        event = event or ident
        known = {p: self.get(p) for group in groups for p in group}  # parents must exist: no cycles
        verified, outcome = self.isolation == "none", "unknown"
        if receipt is not None and self.trust is not None and origin == "observed":
            fields = self.trust.verify(receipt, agent=agent, event=event, text=text)
            if fields and not self.db.execute("SELECT 1 FROM nonces WHERE nonce=?", (fields["nonce"],)).fetchone():
                self.db.execute("INSERT INTO nonces VALUES (?)", (fields["nonce"],))
                verified, outcome = True, fields["status"]
        row = (ident, kind, text, origin, source, event, agent, float(reliability), posture,
               json.dumps(groups), float(time.time() if at is None else at),
               json.dumps(receipt.to_dict()) if receipt else None)
        leaf = merkle.leaf_hash(canonical(list(row)))
        self.db.execute(f"INSERT INTO records ({','.join(_FIELDS)},leaf) VALUES ({','.join('?' * 13)})",
                        (*row, leaf))
        self.db.executemany("INSERT INTO edges VALUES (?,?)", [(p, ident) for p in known])
        degree, status = self._degree(kind, origin, event, agent, reliability, posture, groups, verified, known)
        self.db.execute("INSERT INTO degrees VALUES (?,?,?,?,?)", (ident, degree, int(verified), status, outcome))
        frontier = [(size, bytes.fromhex(h)) for size, h in self.meta("frontier", [])]
        frontier = merkle.append(frontier, leaf)
        size, root = sum(s for s, _ in frontier), merkle.frontier_root(frontier).hex()
        self.set_meta("frontier", [(s, h.hex()) for s, h in frontier])
        self.set_meta("checkpoint", {"size": size, "root": root, "mac": self._mac(size, root)})
        return self.get(ident)

    @staticmethod
    def _degree(kind, origin, event, agent, reliability, posture, groups, verified, known) -> tuple[float, str]:
        if kind != "memory":
            return 0.0, "live"
        if not groups:
            own = posture == "asserted" and agent == "self" and origin in FIRSTHAND and verified
            return (float(reliability) if own else 0.0), "live"
        alive = [g for g in groups if all(known[p].status == "live" for p in g)]
        if not alive:
            return 0.0, "revoked"
        status = "live" if len(alive) == len(groups) else "stale"
        best = 0.0
        for group in alive:
            product = 1.0
            for parent in group:
                record = known[parent]
                product *= record.degree if record.event == event else 0.0
            best = max(best, product)
        return (float(reliability) * best if posture == "asserted" else 0.0), status

    # -- revocation ----------------------------------------------------------------------------
    def revoke(self, target, *, reason: str = "", by: str = "operator") -> dict[str, list[str]]:
        """Revoke a record (or every leaf of a source). Recomputes its descendants only."""
        target = target.id if isinstance(target, Record) else str(target)
        hit = [row[0] for row in self.db.execute(
            "SELECT id FROM records WHERE kind='memory' AND (id=? OR (source=? AND groups='[]'))", (target, target))]
        if not hit:
            raise KeyError(target)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._insert(reason or "revoked", "configuration", source=by, event=target, agent="self",
                         reliability=1.0, posture="asserted", parents=(), justifications=None, receipt=None,
                         at=None, kind="revocation")
            queue, below = list(hit), set()
            while queue:
                for (child,) in self.db.execute("SELECT child FROM edges WHERE parent=?", (queue.pop(),)).fetchall():
                    if child not in below:
                        below.add(child)
                        queue.append(child)
            self.db.executemany("UPDATE degrees SET degree=0, status='revoked' WHERE id=?", [(i,) for i in hit])
            report = {"revoked": list(hit), "stale": []}
            order = sorted(below - set(hit), key=lambda i: self.db.execute(
                "SELECT seq FROM records WHERE id=?", (i,)).fetchone()[0])  # parents before children
            for ident in order:
                record = self.get(ident)
                if record.status == "revoked":
                    continue
                known = {p: self.get(p) for p in record.parents}
                degree, status = self._degree(record.kind, record.origin, record.event, record.agent,
                                              record.reliability, record.posture, record.groups, record.verified, known)
                self.db.execute("UPDATE degrees SET degree=?, status=? WHERE id=?", (degree, status, ident))
                if status != "live":
                    report["stale" if status == "stale" else "revoked"].append(ident)
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return report

    # -- reading -------------------------------------------------------------------------------
    @staticmethod
    def _record(row: tuple) -> Record:
        v = dict(zip(_FIELDS, row))
        degree, verified, status, outcome = row[len(_FIELDS):]
        groups = tuple(tuple(g) for g in json.loads(v["groups"]))
        parents = tuple(dict.fromkeys(p for g in groups for p in g))
        return Record(v["id"], v["text"], v["origin"], v["source"], v["event"], v["agent"], v["reliability"],
                      v["posture"], parents, v["at"], groups, v["kind"], degree, bool(verified), status, outcome)

    def _select(self, where: str = "", args: tuple = ()) -> list[Record]:
        sql = f"SELECT {_JOINED} FROM records r JOIN degrees d ON d.id=r.id {where} ORDER BY r.seq"
        return [self._record(row) for row in self.db.execute(sql, args)]

    def get(self, ident: str) -> Record:
        found = self._select("WHERE r.id=?", (ident,))
        if not found:
            raise KeyError(ident)
        return found[0]

    def records(self) -> list[Record]:
        return self._select("WHERE r.kind='memory'")

    def since(self, seq: int) -> tuple[list[Record], int]:
        last = self.db.execute("SELECT COALESCE(MAX(seq),0) FROM records").fetchone()[0]
        return self._select("WHERE r.kind='memory' AND r.seq>? AND r.seq<=?", (seq, last)), last

    def item(self, ident: str) -> Item:
        """The lineage graph behind a record, ready for `corroboration`."""
        built: dict[str, Item] = {}
        stack = [ident]
        while stack:
            record = self.get(stack[-1])
            missing = [p for p in record.parents if p not in built]
            if missing:
                stack.extend(missing)
                continue
            stack.pop()
            built[record.id] = Item(record.id, record.origin, record.event, record.agent, record.reliability,
                                    record.posture, tuple(built[p] for p in record.parents))
        return built[ident]

    def leaves(self) -> list[bytes]:
        return [row[0] for row in self.db.execute("SELECT leaf FROM records ORDER BY seq")]

    def verify(self, expected_head: str | None = None) -> bool:
        """Records, checkpoint and cached degrees agree; optionally the log extends an external `head()`."""
        leaves = []
        for *row, stored in self.db.execute(f"SELECT {','.join(_FIELDS)},leaf FROM records ORDER BY seq"):
            if merkle.leaf_hash(canonical(row)) != stored:
                return False
            leaves.append(stored)
        point = self.checkpoint()
        root = merkle.root(leaves).hex()
        if point["size"] != len(leaves) or point["root"] != root:
            return False
        if not hmac.compare_digest(point["mac"], self._mac(len(leaves), root)):
            return False
        if expected_head:
            size, old = expected_head.split(":")
            if int(size) > len(leaves) or merkle.root(leaves[:int(size)]).hex() != old:
                return False
        return self._degrees_agree()

    def _degrees_agree(self) -> bool:
        cached = {r.id: r for r in self._select()}
        revoked: set[str] = set()
        rebuilt: dict[str, Record] = {}
        for event, kind, source in self.db.execute("SELECT event,kind,source FROM records WHERE kind='revocation'"):
            revoked |= {r.id for r in cached.values() if r.id == event or (r.source == event and not r.groups)}
        nonces: set[str] = set()
        receipts = dict(self.db.execute("SELECT id,receipt FROM records"))
        for record in cached.values():
            verified = self.isolation == "none"
            if receipts[record.id] and self.trust and record.origin == "observed":
                receipt = Receipt.from_dict(json.loads(receipts[record.id]))
                fields = self.trust.verify(receipt, agent=record.agent, event=record.event, text=record.text)
                if fields and fields["nonce"] not in nonces:
                    nonces.add(fields["nonce"])
                    verified = True
            if record.id in revoked:
                degree, status = 0.0, "revoked"
            else:
                degree, status = self._degree(record.kind, record.origin, record.event, record.agent,
                                              record.reliability, record.posture, record.groups, verified, rebuilt)
            if abs(degree - record.degree) > 1e-9 or status != record.status:
                return False
            rebuilt[record.id] = record
        return True


def migrate(old: str, new: str, *, trust_legacy: bool = False) -> int:
    """Copy a 2.0 ledger into a new 3.0 one. The old file is only read."""
    if os.path.exists(new):
        raise FileExistsError(new)
    source = sqlite3.connect(f"file:{os.path.abspath(old)}?mode=ro", uri=True)
    fields = ("id", "text", "origin", "source", "event", "agent", "reliability", "posture", "parents", "at")
    previous, rows = "", []
    for *row, stored in source.execute(f"SELECT {','.join(fields)},hash FROM flk ORDER BY seq"):
        payload = json.dumps([previous, *row], ensure_ascii=False, separators=(",", ":"))
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != stored:
            raise ValueError("the 2.0 hash chain is broken")
        previous = stored
        rows.append(dict(zip(fields, row)))
    source.close()
    ledger = Ledger(new, isolation="none" if trust_legacy else "isolated")
    names: dict[str, str] = {}
    for r in rows:
        record = ledger.add(r["text"], r["origin"], source=r["source"], agent=r["agent"],
                            event=None if r["event"] == r["id"] else r["event"], reliability=r["reliability"],
                            posture=r["posture"], parents=tuple(names[p] for p in json.loads(r["parents"])), at=r["at"])
        names[r["id"]] = record.id
    ledger.set_meta("legacy_trusted", trust_legacy)
    ledger.db.close()
    return len(rows)
