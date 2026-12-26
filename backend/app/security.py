"""Single-operator safeguards. Not a multi-tenant authorization layer."""
import hmac
from urllib.parse import urlsplit

from flask import g, jsonify, request
from flask_cors import CORS

from .utils.errors import INTERNAL_ERROR
from .utils.rate_limit import bucket_from_env

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")

# POST endpoints that spend LLM/Zep quota or start processes.
EXPENSIVE_PATHS = frozenset({
    "/api/graph/ontology/generate",
    "/api/graph/build",
    "/api/simulation/prepare",
    "/api/simulation/start",
    "/api/simulation/generate-profiles",
    "/api/simulation/interview",
    "/api/simulation/interview/batch",
    "/api/simulation/interview/all",
    "/api/report/generate",
    "/api/report/chat",
})

CONTENT_SECURITY_POLICY = (
    "script-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'"
)


def _hostname(value: str) -> str:
    """Hostname without port or IPv6 brackets, lower-cased."""
    value = value.strip()
    if value.count(":") > 1 and not value.startswith("["):
        value = f"[{value}]"
    try:
        return (urlsplit(value if "//" in value else f"//{value}").hostname or "").rstrip(".")
    except ValueError:
        return ""


def _redact(value):
    """Return (clean value, changed) with internal details removed at any depth."""
    if isinstance(value, dict):
        clean, changed = {}, False
        for key, item in value.items():
            if key in ("traceback", "process_pid"):
                changed = True
                continue
            if (
                key in ("error", "message")
                and isinstance(item, str)
                and "Traceback (most recent call last)" in item
            ):
                clean[key], changed = INTERNAL_ERROR, True
                continue
            clean[key], item_changed = _redact(item)
            changed = changed or item_changed
        return clean, changed
    if isinstance(value, list):
        pairs = [_redact(item) for item in value]
        return [item for item, _ in pairs], any(changed for _, changed in pairs)
    return value, False


def _too_many(seconds: int):
    return jsonify(success=False, error="Too many requests; try again later"), 429, {
        "Retry-After": str(seconds)
    }


def configure_security(app):
    allowed = tuple(app.config.get("ALLOWED_ORIGINS", ()))
    if "*" in allowed:
        raise ValueError("Wildcard CORS origins are not supported")
    trusted = {
        _hostname(host)
        for host in (*LOCAL_HOSTS, *app.config.get("ALLOWED_HOSTS", ()), *allowed)
    } - {""}
    expensive = bucket_from_env("RATE_LIMIT_EXPENSIVE", "30/60")
    auth_failures = bucket_from_env("RATE_LIMIT_AUTH", "10/60")
    app.extensions["rate_limits"] = {"expensive": expensive, "auth": auth_failures}
    CORS(app, resources={r"/api/*": {"origins": allowed}}, supports_credentials=True)

    @app.before_request
    def authorize():
        if request.path == "/health":
            return None
        # Host check first: a DNS-rebound page is "same origin" with itself.
        if _hostname(request.host) not in trusted:
            return jsonify(success=False, error="Host not allowed; set TRUSTED_HOSTS"), 403
        if request.path == "/demo" or request.path.startswith("/demo/"):
            return None
        origin = request.headers.get("Origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
            if origin.rstrip("/") not in allowed and origin.rstrip("/") != request.host_url.rstrip("/"):
                return jsonify(success=False, error="Origin not allowed"), 403
        if request.method == "OPTIONS":
            return None
        client = request.remote_addr or "unknown"
        username = app.config.get("ACCESS_USERNAME", "")
        password = app.config.get("ACCESS_PASSWORD", "")
        if username or password:
            attempted = "Authorization" in request.headers
            limits = app.extensions["rate_limits"]["auth"]
            if attempted and limits and (wait := limits.retry_after(client)):
                return _too_many(wait)
            auth = request.authorization
            valid = auth and auth.type == "basic" and username and password
            if valid:
                valid_user = hmac.compare_digest((auth.username or "").encode(), username.encode())
                valid_pass = hmac.compare_digest((auth.password or "").encode(), password.encode())
                valid = valid_user and valid_pass
            if not valid:
                if attempted and limits:
                    limits.consume(client)
                return jsonify(success=False, error="Authentication required"), 401, {
                    "WWW-Authenticate": 'Basic realm="SociMorrow", charset="UTF-8"'
                }
        limits = app.extensions["rate_limits"]["expensive"]
        if limits and request.method == "POST" and request.path.rstrip("/") in EXPENSIVE_PATHS:
            if wait := limits.consume(client):
                return _too_many(wait)
        return None

    @app.after_request
    def redact_internal_errors(response):
        if request.path.startswith("/api/"):
            payload = response.get_json(silent=True) if response.is_json else None
            if isinstance(payload, (dict, list)):
                payload, changed = _redact(payload)
                if (
                    response.status_code >= 500
                    and isinstance(payload, dict)
                    and "error" in payload
                    and not g.get("public_error", False)
                ):
                    payload["error"] = INTERNAL_ERROR
                    changed = True
                if changed:
                    response.set_data(app.json.dumps(payload))
            response.headers["Cache-Control"] = "no-store"
        if response.mimetype == "text/html":
            response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response
