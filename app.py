# app.py
# PURPOSE: Main entry point for the GrievanceIQ Flask application.

import os
from flask import Flask, render_template

from config import BASE_DIR, Config
from backend.models.db import close_db, init_db
from backend.routes import register_routes
from database.seed_data import seed_database


def create_app(test_config: dict | None = None) -> Flask:
    """Create, configure, and initialize the GrievanceIQ Flask application."""
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "frontend", "templates"),
        static_folder=os.path.join(BASE_DIR, "frontend", "static"),
    )

    # Load default configuration
    app.config.from_object(Config)

    # Allow overrides during automated tests
    if test_config:
        app.config.update(test_config)

    # Ensure database connections close cleanly after every request
    app.teardown_appcontext(close_db)

    # Register blueprints
    register_routes(app)

    # Apply standard HTTP security headers to every response
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response

    # Register friendly error pages
    @app.errorhandler(404)
    def not_found_error(error):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page or Grievance Not Found",
                message="The page or complaint record you requested could not be found.",
            ),
            404,
        )

    @app.errorhandler(500)
    def internal_error(error):
        return (
            render_template(
                "error.html",
                code=500,
                title="Internal Server Error",
                message="Something went wrong on the server. Please try again shortly.",
            ),
            500,
        )

    # Initialize SQLite tables (and seed demo data if running normally and DB is empty)
    with app.app_context():
        db_path = app.config["DATABASE_PATH"]
        init_db(db_path)
        if not app.config.get("TESTING", False):
            seed_database(db_path)

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=bool(app.config.get("DEBUG", False)))
