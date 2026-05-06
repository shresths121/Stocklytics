# =============================================================================
# app/__init__.py  —  Flask application factory
# Initializes the Flask app, registers blueprints, and configures logging.
# =============================================================================

from __future__ import annotations

import logging
import os
from flask import Flask


def create_app() -> Flask:
    """
    Application factory: creates and configures the Flask app instance.
    
    Returns:
        Flask app instance with routes registered and logging configured.
    """
    # Construct absolute paths to templates and static folders
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_dir = os.path.join(base_dir, "templates")
    static_dir = os.path.join(base_dir, "static")
    
    app = Flask(
        __name__,
        template_folder=template_dir,
        static_folder=static_dir,
        static_url_path="/static"
    )

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(name)s — %(levelname)s: %(message)s",
    )

    # Register blueprints
    from app.routes.sector import sector_bp
    from app.routes.geopolitics import geo_bp

    app.register_blueprint(sector_bp)
    app.register_blueprint(geo_bp)

    return app
