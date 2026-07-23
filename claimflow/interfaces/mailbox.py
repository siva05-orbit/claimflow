"""MailboxConnector: abstracts the source mailbox (Gmail today, M365/IMAP
later). See PLAN.md, Stage 0 — Ingest.
"""

from abc import ABC, abstractmethod
from typing import Any


class MailboxConnector(ABC):
    """Port for polling and fetching mail from a mailbox provider."""

    @abstractmethod
    def list_new_messages(self) -> list[str]:
        """Return IDs of messages not yet seen by the pipeline."""
        ...

    @abstractmethod
    def fetch_message(self, message_id: str) -> Any:
        """Fetch a single message (headers, body, attachments) by ID."""
        ...

    @abstractmethod
    def fetch_thread(self, thread_id: str) -> Any:
        """Fetch all messages belonging to a conversation thread."""
        ...
