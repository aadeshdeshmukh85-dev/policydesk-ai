"""Role-scoped policy indexing and hybrid retrieval. Small enough to inspect end-to-end."""

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import ROLES
from .guards import normalize, redact, suspicious


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[A-Z]{2,6}-[0-9]{2,4}$")
    title: str = Field(min_length=2, max_length=90)
    file: str
    roles: list[str] = Field(min_length=1)
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+$")

    @field_validator("roles")
    @classmethod
    def access(cls, value):
        if not set(value) <= set(ROLES):
            raise ValueError("Unknown role in policy manifest")
        return value


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    section: str
    version: str
    text: str
    roles: tuple[str, ...]

    def view(self):
        out = asdict(self)
        out.pop("roles")
        return out


def parts(path: Path):
    if path.stat().st_size > 2_000_000:
        raise ValueError("File too large for this lab")
    if path.suffix == ".pdf":
        from pypdf import PdfReader

        doc = PdfReader(path, strict=True)
        if doc.is_encrypted or len(doc.pages) > 40:
            raise ValueError("Use an unencrypted text PDF with at most 40 pages")
        for number, page in enumerate(doc.pages, 1):
            text = normalize(page.extract_text() or "")
            if not text:
                raise ValueError("Empty page. Run OCR outside PolicyDesk AI first.")
            while text:
                end = len(text) if len(text) <= 1100 else max(1, text.rfind(" ", 0, 1100))
                if end < 2:
                    raise ValueError("Unexpected PDF layout")
                yield f"Page {number}", text[:end]
                text = text[end:].strip()
    elif path.suffix == ".md":
        data = path.read_text(encoding="utf-8-sig")
        if not data.startswith("## "):
            raise ValueError("Start the policy with a level-two heading")
        for chunk in re.split("^## ", data, flags=re.M)[1:]:
            title, _, body = chunk.partition("\n")
            yield normalize(title), normalize(body)
    else:
        raise ValueError("Only .md and .pdf policies are accepted")


def ingest(root):
    """Only operator-approved files are eligible. Fail startup on invalid policies."""
    root = root.resolve()
    raw = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    seen = set()
    passages = []
    for row in raw:
        item = Source.model_validate(row)
        path = (root / item.file).resolve()
        if path.parent != root or item.id in seen or not path.is_file():
            raise ValueError(f"Check file path and unique ID for {item.id}")
        seen.add(item.id)
        sections = list(parts(path))
        if not sections:
            raise ValueError(f"No extractable sections in {item.id}")
        for i, (section, content) in enumerate(sections, 1):
            joined = " ".join([item.title, section, content])
            if (
                not 1 <= len(section) <= 120
                or not 2 <= len(content) <= 1600
                or suspicious(joined)
                or redact(joined)[1]
                or re.search(r"(?i)(https?://|javascript:|<script|data:text/)", joined)
            ):
                raise ValueError(f"Review untrusted or malformed content in {item.id} section {i}")
            passages.append(
                Passage(
                    f"{item.id}.{i}", item.title, section, item.version, content, tuple(item.roles)
                )
            )
    if not passages:
        raise ValueError("The knowledge base must contain at least one policy")
    return passages


_STOP_WORDS = """
a able about above access all allowed also am an and any anywhere applicable apply approval
approve approved are as ask at available be book booking by can cap code company companys
contact cost could count current date day days describe details did do does duration during
each eligibility eligible email employee employees entitled entitlement explain fee file find
for frequently from full get getting give guidelines had has have help here how i if in
include information internal into is its just know last like limit list long many max maximum
may me minimum much my need needed needful normal number of officewise often on only or our
overview paid pan people per permitted please policies policy procedure process provide
receive regarding removed request required requirement right rules secret see share should
show standard stay submit submitted summarise summarize summary take taking team tell that the
their there this time times to type us use used usually want way we weekly what when where
which who why will with within would year yearly you your
"""
_SKIP = frozenset(_STOP_WORDS.split())
_ALIASES = {
    "vacation": "leave",
    "receipts": "receipt",
    "deadline": "deadlines",
    "filing": "expense",
    "stolen": "lost",
    "remotework": "remote",
    "trips": "travel",
    "trip": "travel",
    "passwords": "password",
    "laptops": "laptop",
    "pto": "leave",
    "leaves": "leave",
    "holiday": "holidays",
    "sickness": "sick",
    "ill": "sick",
    "wfh": "remote",
    "hybrid": "remote",
    "remotely": "remote",
    "home": "remote",
    "house": "remote",
    "carryover": "carry",
    "rollover": "carry",
    "unused": "carry",
    "carried": "carry",
    "roll": "carry",
    "claims": "expense",
    "claim": "expense",
    "expenses": "expense",
    "reimburse": "reimbursement",
    "reimbursements": "reimbursement",
    "food": "meal",
    "meals": "meal",
    "dinner": "meal",
    "lunch": "meal",
    "hotels": "hotel",
    "accommodation": "hotel",
    "lodging": "hotel",
    "cabs": "taxi",
    "cab": "taxi",
    "phish": "phishing",
    "suspicious": "phishing",
    "emails": "email",
    "salaries": "salary",
    "payroll": "salary",
    "compensation": "salary",
    "payslip": "salary",
    "courses": "learning",
    "training": "learning",
    "certification": "learning",
    "certifications": "learning",
    "educational": "learning",
    "forgot": "reset",
    "forgotten": "reset",
    "broken": "replacement",
    "payments": "payment",
    "payday": "payment",
    "replaced": "replacement",
    "reimbursed": "reimbursement",
    "maternity": "parental",
    "paternity": "parental",
    "safety": "sensitive",
    "privacy": "sensitive",
    "hours": "hour",
    "centre": "center",
}


def tokens(text):
    text = (
        text.lower()
        .replace("it policy", "it support")
        .replace("last date", "deadline")
        .replace("how long does reimbursement take", "payment timeline")
        .replace("work from home", "remote")
        .replace("pay bands", "salary bands")
    )
    return [
        _ALIASES.get(w, w)
        for w in re.findall(r"[a-z0-9]+", text)
        if len(w) > 1 and w != "it" and w not in _SKIP and not w.isdigit()
    ]


def embed(model, texts):
    with httpx.Client(trust_env=False, timeout=45) as client:
        resp = client.post(
            "http://127.0.0.1:11434/api/embed",
            json={"model": model, "input": texts, "truncate": False},
        )
        resp.raise_for_status()
        vectors = resp.json()["embeddings"]
    if len(vectors) != len(texts) or not vectors or not 1 <= len(vectors[0]) <= 4096:
        raise ValueError("Bad embedding shape")
    for row in vectors:
        if len(row) != len(vectors[0]) or not all(math.isfinite(v) for v in row) or not any(row):
            raise ValueError("Invalid embedding vector")
    return vectors


def cosine(x, y):
    if len(x) != len(y):
        raise ValueError("Embedding dimension changed, restart the index")
    norm = math.sqrt(sum(a * a for a in x) * sum(b * b for b in y))
    return sum(a * b for a, b in zip(x, y, strict=True)) / norm if norm else 0.0


def vector(tokens_, vocab):
    counts = Counter(tokens_)
    return [(1 + math.log(counts[k])) * v if k in counts else 0.0 for k, v in vocab.items()]


class PostgresVectors:
    """pgvector holds IDs, roles and vectors. The curated corpus is authoritative."""

    def __init__(self, dsn, docs, vectors, revision):
        import psycopg

        self.connect = lambda: psycopg.connect(dsn, connect_timeout=6)
        self.revision = revision
        with self.connect() as con:
            con.execute("CREATE EXTENSION IF NOT EXISTS vector")
            con.execute("""CREATE TABLE IF NOT EXISTS policydesk_chunks(
                revision text, passage text, roles text[] NOT NULL, embedding vector NOT NULL,
                PRIMARY KEY(revision,passage))""")
            # Dedicated single-workspace table. Drop derived data for removed policies.
            con.execute("LOCK TABLE policydesk_chunks IN SHARE ROW EXCLUSIVE MODE")
            con.execute("DELETE FROM policydesk_chunks")
            with con.cursor() as cur:
                cur.executemany(
                    "INSERT INTO policydesk_chunks VALUES (%s,%s,%s,%s::vector)",
                    [
                        (revision, p.id, list(p.roles), json.dumps(v))
                        for p, v in zip(docs, vectors, strict=True)
                    ],
                )

    def search(self, role, q):
        if not any(q):
            return {}
        with self.connect() as con:
            rows = con.execute(
                """SELECT passage,1-(embedding <=> %s::vector) AS score FROM policydesk_chunks
                    WHERE revision=%s AND %s=ANY(roles) ORDER BY score DESC""",
                (json.dumps(q), self.revision, role),
            ).fetchall()
        return dict(rows)


class Index:
    def __init__(self, cfg):
        self.docs = ingest(cfg.corpus)
        self.model = cfg.embedding
        terms = [tokens(p.section) * 3 + tokens(p.text) for p in self.docs]
        df = Counter(t for row in terms for t in set(row))
        self.vocab = {k: math.log((len(terms) + 1) / (n + 1)) + 1 for k, n in sorted(df.items())}
        vectors = (
            embed(self.model, [p.section + "\n" + p.text for p in self.docs])
            if self.model
            else [vector(row, self.vocab) for row in terms]
        )
        self.vec = {p.id: v for p, v in zip(self.docs, vectors, strict=True)}
        revision = hashlib.sha256((str(self.docs) + self.model).encode()).hexdigest()
        self.pg = (
            PostgresVectors(cfg.postgres, self.docs, vectors, revision) if cfg.postgres else None
        )

    def visible(self, role):
        return [p for p in self.docs if role in p.roles]

    def search(self, q, role):
        scope = self.visible(role)
        words = set(tokens(q))
        if not words or not scope:
            return []
        # Do not interpret any shared keyword as support for a novel subject.
        if not self.model and len(
            words - {t for p in scope for t in tokens(p.section + " " + p.text)}
        ) >= max(1, math.ceil(len(words) * 0.5)):
            return []
        v = embed(self.model, [q])[0] if self.model else vector(tokens(q), self.vocab)
        distances = (
            self.pg.search(role, v) if self.pg else {p.id: cosine(v, self.vec[p.id]) for p in scope}
        )
        results = []
        for p in scope:
            if p.id not in distances:
                continue
            heading = set(tokens(p.section))
            body = set(tokens(p.text))
            hits = words & (heading | body)
            coverage = len(hits) / len(words)
            similar = distances[p.id]
            if (not hits or coverage < 0.34) and (not self.model or similar < 0.76):
                continue
            title_hits = len(heading & words)
            # A rare word in the body alone is weak evidence.
            if not title_hits and len(hits) < 2 and similar < (0.68 if self.model else 0.27):
                continue
            score = 0.42 * similar + 0.23 * coverage + 0.35 * title_hits / max(1, len(heading))
            if score >= 0.29:
                results.append((score, p))
        results.sort(key=lambda r: -r[0])
        return [p for _, p in results[:3]]
