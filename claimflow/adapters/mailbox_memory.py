"""In-memory MailboxConnector adapter for development and tests.

Seeded with synthetic / redacted `RawMessage`s so the pipeline runs end-to-end
without touching a real mailbox — the hard gate in PLAN.md §7 (no real claim
mail until DPO clearance). Swap for a Gmail adapter for real runs.
"""

from __future__ import annotations

from claimflow.interfaces.mailbox import MailboxConnector
from claimflow.models.envelope import RawMessage


class InMemoryMailbox(MailboxConnector):
    def __init__(self, messages: list[RawMessage] | None = None) -> None:
        self._messages: dict[str, RawMessage] = {}
        for msg in messages or []:
            self.add(msg)

    def add(self, message: RawMessage) -> None:
        self._messages[message.message_id] = message

    def list_new_messages(self) -> list[str]:
        return list(self._messages)

    def fetch_message(self, message_id: str) -> RawMessage:
        return self._messages[message_id]

    def fetch_thread(self, thread_id: str) -> list[RawMessage]:
        return [m for m in self._messages.values() if m.thread_id == thread_id]
