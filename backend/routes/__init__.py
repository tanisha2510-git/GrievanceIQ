# backend/routes/__init__.py
# PURPOSE: Registers all Flask route blueprints on the application.

from backend.routes.analytics_routes import analytics_bp
from backend.routes.complaint_routes import complaint_bp
from backend.routes.dashboard_routes import dashboard_bp


def register_routes(app) -> None:
    """Attach all blueprints to the Flask app instance."""
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(complaint_bp)
    app.register_blueprint(analytics_bp)
