"""Backoff for the application-level LLM retry loops.

Clients used inside those loops are created with ``max_retries=0`` so SDK and
application retries do not multiply.
"""

MAX_RETRY_DELAY = 60.0


def retry_delay(error: Exception, attempt: int) -> float:
    """Seconds to wait after failed ``attempt`` (0-based); honors Retry-After."""

    status = getattr(error, "status_code", None)
    headers = getattr(getattr(error, "response", None), "headers", None) or {}
    try:
        requested = float(headers.get("retry-after"))
    except (TypeError, ValueError):
        requested = None
    if requested is not None and requested >= 0:
        return min(requested, MAX_RETRY_DELAY)
    if status in (429, 503):
        return min(5.0 * 2 ** attempt, MAX_RETRY_DELAY)
    return float(attempt + 1)
