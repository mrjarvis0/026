"""The conductor: the one way agents talk to each other.

Agents never call each other (AGENTS.md section 5). A question goes through the message bus, which applies
the sentinel gate and the budget and writes the trace, so every conversation can be replayed.
"""
from __future__ import annotations

import json

from orchestrator.event_bus import MessageBus
from orchestrator.event_bus.message import Message, Response

NAME = "orchestrator"
ANSWER_CHARS = 400


class Conductor:
    def __init__(self, bus: MessageBus) -> None:
        self.bus = bus

    def ask(self, sender: str, to: str, intent: str, **payload) -> Response:
        """`sender` asks agent `to`. Read-only question; the bus refuses anyone but agents and the orchestrator."""
        return self.bus.send(Message(to=to, type="task.query", payload={**payload, "intent": intent}, sender=sender))

    def roll_call(self, intents: dict[str, str]) -> dict:
        """Ask every agent in `intents` one question. A failure is part of the answer, never an exception."""
        out = {}
        for agent, intent in intents.items():
            r = self.ask(NAME, agent, intent)
            answer = json.dumps(r.payload, default=str) if r.ok else r.reason
            out[agent] = {"ok": r.ok, "status": r.status, "intent": intent, "answer": answer[:ANSWER_CHARS],
                          "trace_id": r.trace_id}
        return out
