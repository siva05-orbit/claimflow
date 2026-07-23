"""LLMClient: single model-agnostic entry point used by both classify
(Stage 2) and extract (Stage 3), so swapping hosted <-> on-prem models is a
config change, not a rewrite. See PLAN.md §4 and Stage 2/3.
"""

from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class LLMClient(ABC):
    """Port for structured-output model calls."""

    @abstractmethod
    def complete(self, prompt: str, response_model: type[ResponseModel]) -> ResponseModel:
        """Run prompt through the model and parse the result into response_model."""
        ...
