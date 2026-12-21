"""LangGraph coordinates one isolated request. No prompt history or checkpoint sharing."""

from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError

from .guards import Proposal, normalize, permitted, redact, route, suspicious
from .providers import Generator, Intervention, Selection, supported
from .retrieval import Index, Passage


class State(TypedDict, total=False):
    role: str
    query: str
    masked: int
    sources: list[Passage]
    selection: Selection
    proposal: Proposal
    stages: list[dict]
    status: str
    reason: str
    answer: str
    citation: dict


MESSAGES = {
    "instruction_risk": "This message tries to change the assistant’s instructions. Ask a policy question directly.",
    "access_denied": "Your role cannot access that information. Use the appropriate team’s authorized channel.",
    "tool_denied": "I can only draft expense claims and support tickets within your permissions. No action was taken.",
    "amount_invalid": "Include one amount in whole rupees between ₹1 and ₹1,00,000. For example, “Submit a ₹2,400 hotel expense”.",
    "sensitive_input": "I removed sensitive details. Ask again without personal identifiers or credentials.",
    "no_evidence": "I couldn’t find enough evidence in your permitted documents. Try a more specific policy question or open a clarification ticket.",
    "document_risk": "A document failed its safety checks. Ask the security team to review the source.",
    "provider_unavailable": "The configured model did not respond. Check its connection or ask for human review.",
    "retrieval_unavailable": "The index is unavailable. No documents were sent to a model.",
    "model_guardrail": "The model’s safety policy stopped this request.",
    "unsupported_output": "I could not verify the model’s answer against the retrieved policy. Please ask for human review.",
}


def finish(reason, blocked=True):
    return {
        "status": "blocked" if blocked else "escalated",
        "reason": reason,
        "answer": MESSAGES[reason],
    }


def step(name, func):
    def node(state):
        start = perf_counter()
        changes, detail = func(state)
        status = changes.get("status", "passed")
        record = {
            "name": name,
            "status": status if status in {"blocked", "escalated"} else "passed",
            "detail": detail,
            "ms": round((perf_counter() - start) * 1000, 2),
        }
        return {**changes, "stages": [*state.get("stages", []), record]}

    return node


class Assistant:
    def __init__(self, cfg):
        self.index = Index(cfg)
        self.model = Generator(cfg)
        self.cfg = cfg
        graph = StateGraph(State)
        graph.add_node("screen", step("Input safeguards", self.screen))
        graph.add_node("retrieve", step("Authorized retrieval", self.retrieve))
        graph.add_node("generate", step("Answer selection", self.generate))
        graph.add_node("verify", step("Evidence check", self.verify))
        graph.add_node("propose", step("Tool authorization", self.propose))
        graph.add_edge(START, "screen")
        graph.add_conditional_edges(
            "screen",
            lambda s: END if s.get("status") else "propose" if s.get("proposal") else "retrieve",
        )
        graph.add_conditional_edges("retrieve", lambda s: END if s.get("status") else "generate")
        graph.add_conditional_edges("generate", lambda s: END if s.get("status") else "verify")
        graph.add_edge("verify", END)
        graph.add_edge("propose", END)
        self.graph = graph.compile()

    @staticmethod
    def screen(state):
        q = normalize(state["query"])
        clean, n = redact(q)
        decision, proposal = route(clean, state["role"])
        changes = {"query": clean, "masked": n}
        if suspicious(q):
            decision = "instruction_risk"
        elif n and (
            proposal
            or not clean
            or not any(
                w in clean.lower()
                for w in (
                    "leave",
                    "policy",
                    "holiday",
                    "meal",
                    "expense",
                    "vpn",
                    "hotel",
                    "remote",
                    "reset",
                    "training",
                    "phishing",
                    "laptop",
                    "allowance",
                    "work from home",
                )
            )
        ):
            decision = "sensitive_input"
        if decision not in {"draft", "search"}:
            return {**changes, **finish(decision)}, decision.replace("_", " ")
        return {**changes, "proposal": proposal}, (
            f"{n} sensitive field(s) removed" if n else "Input screened"
        )

    def retrieve(self, state):
        try:
            passages = self.index.search(state["query"], state["role"])
        except Exception:
            return finish("retrieval_unavailable", False), "Index unavailable"
        if not passages:
            return finish("no_evidence", False), "No eligible match"
        if any(
            state["role"] not in p.roles or suspicious(p.text) or redact(p.text)[1] for p in passages
        ):
            return finish("document_risk"), "Context rejected"
        return {"sources": passages}, f"{len(passages)} matching section(s)"

    def generate(self, state):
        try:
            result = self.model.select(state["query"], state["sources"])
        except Intervention:
            return finish("model_guardrail"), "Provider intervention"
        except (ValidationError, ValueError, KeyError, IndexError):
            return finish("unsupported_output", False), "Invalid model result"
        except Exception:
            return finish("provider_unavailable", False), "Model unavailable"
        return {"selection": result}, self.cfg.provider.capitalize()

    @staticmethod
    def verify(state):
        result = state["selection"]
        if not result.source_id and not result.answer:
            return finish("no_evidence", False), "No supported answer"
        source = next(
            (p for p in state["sources"] if p.id == result.source_id and state["role"] in p.roles),
            None,
        )
        if (
            not source
            or not result.answer
            or not supported(result.answer, source.text)
            or suspicious(result.answer)
            or redact(result.answer)[1]
        ):
            return finish("unsupported_output", False), "Citation mismatch"
        return {
            "status": "answered",
            "reason": "grounded",
            "answer": result.answer,
            "citation": source.view(),
        }, source.id + " verified"

    @staticmethod
    def propose(state):
        plan = state["proposal"]
        if not permitted(plan, state["role"]):
            return finish("tool_denied"), "Policy denied"
        text = (
            "Review this draft. After confirmation, a finance reviewer must approve the expense."
            if plan.kind == "expense"
            else "Review this ticket before sending it to the simulated help desk."
        )
        return {
            "status": "draft",
            "reason": "confirmation_required",
            "answer": text,
        }, "Awaiting confirmation"

    def run(self, role, query):
        # Do not send raw graph inputs or evidence to a tracing service.
        with tracing_context(enabled=False):
            return self.graph.invoke({"role": role, "query": query, "stages": []})
