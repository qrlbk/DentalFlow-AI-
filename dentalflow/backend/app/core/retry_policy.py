from __future__ import annotations

import random
import socket
from typing import Type

import httpx
import smtplib


def compute_backoff_with_jitter(
    attempt_number: int,
    *,
    base_seconds: float = 5.0,
    max_seconds: float = 300.0,
    jitter_ratio: float = 0.2,
) -> int:
    """
    Exponential backoff with jitter (bounded).

    attempt_number: 1..N
    """

    if attempt_number < 1:
        attempt_number = 1

    exp = base_seconds * (2 ** (attempt_number - 1))
    exp = min(exp, max_seconds)

    # jitter_multiplier in [1-jitter_ratio, 1+jitter_ratio]
    jitter_multiplier = random.uniform(1.0 - jitter_ratio, 1.0 + jitter_ratio)
    value = exp * jitter_multiplier
    return int(max(0.0, min(value, max_seconds)))


def is_retryable_exception(exc: Exception) -> bool:
    """
    Minimal retryability classification.

    Retryable:
    - network/timeouts (httpx, socket)
    - transient provider HTTP status codes (429/5xx)
    - SMTP transient failures
    """

    if isinstance(exc, httpx.TimeoutException):
        return True
    if isinstance(exc, httpx.NetworkError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code in {408, 429, 500, 502, 503, 504}

    if isinstance(exc, (socket.timeout, TimeoutError)):
        return True

    if isinstance(exc, smtplib.SMTPException):
        return True

    # For DB/persistence issues we rely on the caller's policy,
    # but connection-level errors are usually retryable.
    if isinstance(exc, ConnectionError):
        return True

    return False

