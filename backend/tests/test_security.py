import base64
from flask import Flask, jsonify
from app.security import configure_security


def make_app():
    app = Flask(__name__)
    app.config.update(ACCESS_USERNAME="owner", ACCESS_PASSWORD="test-secret",
                      ALLOWED_ORIGINS=("http://localhost:3000",))
    configure_security(app)
    app.add_url_rule("/api/example", endpoint="example", view_func=lambda: jsonify(success=True), methods=["GET", "POST"])
    app.add_url_rule("/api/error", endpoint="error", view_func=lambda: (jsonify(error="private", traceback="private"), 500))
    app.add_url_rule("/health", endpoint="health", view_func=lambda: "ok")
    return app


def auth(password="test-secret"):
    return {"Authorization": "Basic " + base64.b64encode(f"owner:{password}".encode()).decode()}


def test_requires_credentials():
    client = make_app().test_client()
    assert client.get("/health").status_code == 200
    assert client.get("/api/example").status_code == 401
    assert client.get("/api/example", headers=auth("wrong")).status_code == 401
    assert client.get("/api/example", headers=auth()).status_code == 200


def test_blocks_cross_origin_writes_and_redacts_errors():
    client = make_app().test_client()
    assert client.post("/api/example", headers={**auth(), "Origin": "https://other.example"}).status_code == 403
    response = client.post("/api/example", headers={**auth(), "Origin": "http://localhost:3000"})
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    error = client.get("/api/error", headers=auth())
    assert "private" not in error.get_data(as_text=True)
    assert error.headers["Cache-Control"] == "no-store"
