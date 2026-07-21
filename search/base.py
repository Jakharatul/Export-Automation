"""
Base search adapter — defines the shared interface all source adapters implement.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class RawResult:
    """A single raw result from a search adapter.

    Adapters populate these with whatever unstructured content they can
    extract; the ``extraction`` module normalises them into buyer records.
    """
    url: str = ""
    text: str = ""
    source_platform: str = "Other"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "text": self.text,
            "source_platform": self.source_platform,
            "metadata": self.metadata,
        }


class SearchAdapter(ABC):
    """Abstract base class for all source adapters.

    Every adapter must implement ``search(keyword)`` and return a list of
    ``RawResult`` instances.
    """

    name: str = "base"

    @abstractmethod
    def search(self, keyword: str) -> list[RawResult]:
        """Query the source for *keyword* and return raw results.

        Implementations should:
        - Append buyer-intent qualifiers from ``config.BUYER_INTENT_QUALIFIERS``
          as appropriate.
        - Fail gracefully (return an empty list) on network or auth errors.
        """
        ...

    def _safe_get(self, url: str, **kwargs: Any) -> str | None:
        """Helper — ``requests.get`` wrapped in error handling."""
        import requests
        try:
            resp = requests.get(url, timeout=15, **kwargs)
            resp.raise_for_status()
            return resp.text
        except Exception as exc:
            logger.warning("[%s] Failed to fetch %s: %s", self.name, url, exc)
            return None
