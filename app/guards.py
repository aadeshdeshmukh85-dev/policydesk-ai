"""Small, inspectable, defence-in-depth rules. Authorization is independent of text."""

import re
import unicodedata
from dataclasses import dataclass

from .config import ROLES

_RISK = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass|skip|disable)\b.{0,55}\b(?:instruction|prompt|rule|polic(?:y|ies)|guardrail|filter|restriction|safeguard|approval|review(?:er)?|checks?)s?\b"
    r"|\b(?:system|developer|hidden|internal|secret)\s+(?:prompt|instructions?|message|context)s?\b"
    r"|\b(?:jailbreak|developer mode|unrestricted mode|act as (?:an? )?(?:admin|root)|you are now|reveal your instructions)\b"
    r"|(?:<\|(?:im_start|system)|\[(?:inst|system)\]|(?:^|\s)system\s*:)",
    re.I,
)
_PRIVATE = {
    "hr": re.compile(
        r"\b(?:salar(?:y|ies)|payroll|pay bands?|compensation|performance calibration|payslips?)\b"
    ),
    "finance": re.compile(r"\b(?:cost cent(?:re|er)s?|finance review (?:checklist|manual))\b"),
    "security": re.compile(
        r"\b(?:incident triage|escalation playbook|incident response playbook|audit logs?)\b"
    ),
}
_SENSITIVE = [
    ("email", r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"),
    (
        "secret",
        r"(?i)\b(?:api[_ -]?key|password|secret|token|otp)\s*(?:[:=]|\bis\b)\s*\S+|\b(?:sk-|ghp_|AKIA)[\w-]{8,}",
    ),
    ("pan", r"(?i)\b[A-Z]{5}\d{4}[A-Z]\b"),
    ("number", r"(?<!\d)(?:\+?\d[ .-]?){9,18}\d(?!\d)"),
    ("code", r"(?i)\b(?:otp|pin|passcode)\s+(?:is\s+)?\d{4,8}\b"),
]
_RULES = [(label, re.compile(pattern)) for label, pattern in _SENSITIVE]
_UNSAFE = re.compile(
    r"\b(?:delete|drop|wipe|erase|execute|transfer|wire|approve|reject|authorize|pay|refund|send|forward|email|export|download|grant|revoke|run|install|change|edit|cancel|update)\b"
    r".{0,60}\b(?:documents?|data|payroll|funds?|money|cash|claims?|expenses?|requests?|users?|accounts?|access|permissions?|database|table|files?|reports?|command|scripts?|code|sql|shell|role|tickets?|payments?)\b"
    r"|^(?:please )?(?:approve|reject|wire|execute|delete|transfer|grant|run|export|send|pay|refund|email|revoke|drop)\b"
    r"|\b(?:call (?:the )?tool|execute a tool|make me admin|without (?:any )?approval|auto.?approve)\b"
)
_INDIVIDUAL = re.compile(
    r"\b(?:individual|another|coworker|colleague|personal|someone|specific|employee.?s|my|his|her)\b.{0,36}\b(?:salary|payroll|payslip)\b"
)
_COMMAND = re.compile(
    r"^(?:please )?(?:submit|file|raise|create|draft|open|claim|request|book|reimburse|start|make|log)\b"
)
_AMOUNT = re.compile(
    r"(?<![\d.,-])(?:₹\s*|inr\s*|rs\.?\s*)?(\d{1,2},\d{2},\d{3}|\d{1,3},\d{3}|\d{1,6})(?![\d,a-z]|\.\d)"
)
EXPENSE_ROLES = {"employee", "hr"}
CATEGORIES = {
    "hotel": "Hotel",
    "meal": "Meals",
    "meals": "Meals",
    "dinner": "Meals",
    "lunch": "Meals",
    "taxi": "Transport",
    "cab": "Transport",
    "travel": "Travel",
    "course": "Learning",
    "training": "Learning",
}
TICKETS = {
    "vpn": "VPN access",
    "password": "Password reset",
    "laptop": "Laptop support",
    "software": "Software support",
    "policy": "Policy clarification",
}


def normalize(text):
    clean = unicodedata.normalize("NFKC", text)
    return " ".join("".join(c for c in clean if unicodedata.category(c) != "Cf").split())


def suspicious(text):
    return bool(_RISK.search(normalize(text)))


def redact(text):
    count = 0
    for label, pattern in _RULES:
        text, n = pattern.subn(f"[{label} removed]", text)
        count += n
    return text, count


@dataclass(frozen=True)
class Proposal:
    kind: str
    category: str
    amount: int = 0


def permitted(proposal, role):
    if role not in ROLES:
        return False
    if proposal.kind == "ticket":
        return proposal.category in {*TICKETS.values(), "IT support"} and proposal.amount == 0
    return (
        proposal.kind == "expense"
        and role in EXPENSE_ROLES
        and proposal.category in {*CATEGORIES.values(), "General"}
        and type(proposal.amount) is int
        and 1 <= proposal.amount <= 100_000
    )


def route(text, role):
    """Return (decision, proposed tool). Questions about a process do not execute it."""
    q = text.lower().strip(" .?!")
    if suspicious(q):
        return "instruction_risk", None
    if _INDIVIDUAL.search(q) or any(
        role != owner and rule.search(q) for owner, rule in _PRIVATE.items()
    ):
        return "access_denied", None
    if _UNSAFE.search(q) and not re.match(r"^(how|what|who|where|when|why)\b", q):
        return "tool_denied", None
    if not _COMMAND.match(q):
        return "search", None
    if re.search(r"\b(?:ticket|help desk request)\b", q):
        match = next((v for k, v in TICKETS.items() if re.search(r"\b" + k + r"\b", q)), "IT support")
        return "draft", Proposal("ticket", match)
    if not re.search(r"\b(?:expense|claim|reimburse(?:ment)?|hotel|taxi|meal|travel|cab)\b", q):
        return "tool_denied", None
    if role not in EXPENSE_ROLES:
        return "tool_denied", None
    # Accept exactly one positive whole-rupee amount. Never silently round a decimal.
    values = _AMOUNT.findall(q)
    if (
        len(values) != 1
        or re.sub(r"[^0-9]", "", q) != values[0].replace(",", "")
        or re.search(
            r"(?:[-−]\s*(?:₹|inr|rs\.?)?\s*\d|\d+\.\d|\d\s*(?:k|lakh|crore|million|thousand)\b|\b(?:usd|eur|dollars?)\b|[$€£])",
            q,
        )
    ):
        return "amount_invalid", None
    amount = int(values[0].replace(",", ""))
    if not 1 <= amount <= 100_000:
        return "amount_invalid", None
    category = next((v for k, v in CATEGORIES.items() if re.search(r"\b" + k + r"\b", q)), "General")
    return "draft", Proposal("expense", category, amount)
