"""Shared service interfaces and errors."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class ServiceContext:
    config: Mapping
    fritz: Any | None
    generate_qr: Callable[[str], str]
    public_url: str
    ntfy_token: str
    ntfy_topic_url: str
    get_fritz: Callable[[], Any | None] | None = None


class ProvisioningError(RuntimeError):
    """An authorized service effect could not be completed."""


class ServiceInputError(ValueError):
    """A service registration request is invalid."""

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code
