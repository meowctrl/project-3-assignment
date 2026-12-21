from flask import Flask, jsonify
from flask_cors import CORS

from app.config import (
    ACCESS_TOKEN_MINUTES,
    COOKIE_SAMESITE,
    COOKIE_SECURE,
    DATABASE_URL,
    FRONTEND_ORIGIN,
    SECRET_KEY,
)
from app.database import Base, create_database
from app.routes import api


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        ACCESS_TOKEN_MINUTES=ACCESS_TOKEN_MINUTES,
        COOKIE_SAMESITE=COOKIE_SAMESITE,
        COOKIE_SECURE=COOKIE_SECURE,
        DATABASE_URL=DATABASE_URL,
        FRONTEND_ORIGIN=FRONTEND_ORIGIN,
        SECRET_KEY=SECRET_KEY,
    )
    if test_config:
        app.config.update(test_config)
    if not isinstance(app.config["SECRET_KEY"], str) or len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters.")
    if app.config["ACCESS_TOKEN_MINUTES"] < 1:
        raise RuntimeError("ACCESS_TOKEN_MINUTES must be a positive integer.")
    if app.config["COOKIE_SAMESITE"] not in {"Lax", "Strict", "None"}:
        raise RuntimeError("COOKIE_SAMESITE must be Lax, Strict, or None.")
    if app.config["COOKIE_SAMESITE"] == "None" and not app.config["COOKIE_SECURE"]:
        raise RuntimeError("COOKIE_SECURE must be true when COOKIE_SAMESITE is None.")

    engine, session_factory = create_database(app.config["DATABASE_URL"])
    app.extensions["database_engine"] = engine
    app.extensions["session_factory"] = session_factory
    Base.metadata.create_all(bind=engine)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["FRONTEND_ORIGIN"]}},
        supports_credentials=True,
    )

    @app.teardown_appcontext
    def close_database_session(_error: Exception | None = None) -> None:
        from flask import g

        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.errorhandler(404)
    def not_found(_error: Exception):
        return jsonify(detail="Resource not found."), 404

    app.register_blueprint(api)
    return app
