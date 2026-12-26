"""Single-operator safeguards. Not a multi-tenant authorization layer."""
import hmac

from flask import jsonify, request
from flask_cors import CORS


def configure_security(app):
    allowed = tuple(app.config.get("ALLOWED_ORIGINS", ()))
    if "*" in allowed:
        raise ValueError("Wildcard CORS origins are not supported")
    CORS(app, resources={r"/api/*": {"origins": allowed}}, supports_credentials=True)

    @app.before_request
    def authorize():
        if request.path == "/health" or (request.path == "/demo" or request.path.startswith("/demo/")):
            return None
        origin = request.headers.get("Origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
            if origin.rstrip("/") not in allowed and origin.rstrip("/") != request.host_url.rstrip("/"):
                return jsonify(success=False, error="Origin not allowed"), 403
        if request.method == "OPTIONS":
            return None
        username = app.config.get("ACCESS_USERNAME", "")
        password = app.config.get("ACCESS_PASSWORD", "")
        if not username and not password:
            return None
        auth = request.authorization
        valid = auth and auth.type == "basic" and username and password
        if valid:
            valid_user = hmac.compare_digest((auth.username or "").encode(), username.encode())
            valid_pass = hmac.compare_digest((auth.password or "").encode(), password.encode())
            valid = valid_user and valid_pass
        if not valid:
            return jsonify(success=False, error="Authentication required"), 401, {
                "WWW-Authenticate": 'Basic realm="SociMorrow", charset="UTF-8"'
            }
        return None

    @app.after_request
    def redact_internal_errors(response):
        if request.path.startswith("/api/") and response.is_json:
            payload = response.get_json(silent=True)
            if isinstance(payload, dict) and "traceback" in payload:
                payload.pop("traceback")
                if response.status_code >= 500:
                    payload["error"] = "An internal error occurred. Check server logs."
                response.set_data(app.json.dumps(payload))
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response
