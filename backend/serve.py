"""Production, same-origin frontend and API server."""
import os
from pathlib import Path

from flask import abort, redirect, send_from_directory
from waitress import serve
from app import create_app
from app.config import Config


def main():
    errors = Config.validate()
    if not Config.ACCESS_USERNAME or not Config.ACCESS_PASSWORD:
        errors.append("Production requires SOCIMORROW_USERNAME and SOCIMORROW_PASSWORD.")
    if errors:
        raise SystemExit("\n".join(errors))
    if Config.DEBUG:
        raise SystemExit("Disable FLASK_DEBUG for production.")
    dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit("Build the frontend with npm run build first.")
    app = create_app()

    @app.get("/")
    @app.get("/<path:path>")
    def frontend(path=""):
        if path == "api" or path.startswith("api/"):
            abort(404)
        if path == "demo":
            return redirect("/demo/", code=308)
        if path == "demo/":
            return send_from_directory(dist, "demo/index.html")
        if path and (dist / path).is_file():
            return send_from_directory(dist, path)
        if path.startswith(("assets/", "demo/")) or "." in Path(path).name:
            abort(404)
        return send_from_directory(dist, "index.html")

    serve(app, host=os.getenv("FLASK_HOST", "127.0.0.1"),
          port=int(os.getenv("FLASK_PORT", "3000")),
          threads=8, max_request_body_size=Config.MAX_CONTENT_LENGTH)


if __name__ == "__main__":
    main()
