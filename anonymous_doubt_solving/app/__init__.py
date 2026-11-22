import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from flask import Flask, jsonify, render_template, request
from config import Config
from .extensions import db, login_manager, csrf, migrate, limiter


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if not app.testing and os.getenv("FLASK_DEBUG", "0") != "1":
        secret = app.config["SECRET_KEY"]
        if len(secret) < 32 or secret.startswith("replace-with") or secret == "dev-only-change-this-secret-key":
            raise RuntimeError("Set a strong, random SECRET_KEY (at least 32 characters) before production startup.")
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    from . import models  # noqa: F401
    from .auth import bp as auth_bp
    from .main import bp as main_bp
    from .questions import bp as questions_bp
    from .interactions import bp as interactions_bp
    from .api import bp as api_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(questions_bp)
    app.register_blueprint(interactions_bp)
    app.register_blueprint(api_bp, url_prefix="/api/v1")

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify(success=False, message="Resource not found"), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden(_error):
        if request.path.startswith("/api/"):
            return jsonify(success=False, message="Permission denied"), 403
        return "Permission denied", 403

    @app.errorhandler(413)
    def too_large(_error):
        return "Request is too large", 413

    if not app.testing:
        handler = RotatingFileHandler(Path(app.instance_path) / "application.log", maxBytes=1_000_000, backupCount=3)
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        app.logger.addHandler(handler)

    return app
