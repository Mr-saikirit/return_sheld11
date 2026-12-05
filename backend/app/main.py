from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from sqlalchemy import inspect
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.core.security import get_password_hash
from backend.app.database.session import engine, Base, SessionLocal
from backend.app.models.user import User
from backend.app.services.evidence_storage import (
    EvidenceStorageError,
    check_evidence_storage,
)
import backend.app.models  # Ensure all models are registered with Base.metadata
from backend.app.api.v1.api import api_router

from backend.app.ml.model_service import model_service


STATIC_ROOT = Path(__file__).resolve().parents[1] / "static"
CUSTOMER_STATIC_DIR = STATIC_ROOT / "customer"
MERCHANT_STATIC_DIR = STATIC_ROOT / "merchant"
CUSTOMER_INDEX_FILE = CUSTOMER_STATIC_DIR / "index.html"


class FrontendStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        normalized_path = path.replace("\\", "/")
        if normalized_path == "api" or normalized_path.startswith("api/"):
            raise StarletteHTTPException(status_code=404)

        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or Path(path).suffix:
                raise
            return await super().get_response("index.html", scope)


def _migrate_phase4_db_schema():
    """Ensure newly added Phase 4 ML columns exist in risk_assessments table."""
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as conn:
        result = conn.execute(text("PRAGMA table_info(risk_assessments)"))
        existing_cols = {row[1] for row in result.fetchall()}
        if not existing_cols:
            return

        if "rule_score" not in existing_cols:
            conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN rule_score INTEGER"))
        if "ml_probability" not in existing_cols:
            conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN ml_probability FLOAT"))
        if "ml_score" not in existing_cols:
            conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN ml_score INTEGER"))
        if "ml_available" not in existing_cols:
            conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN ml_available BOOLEAN DEFAULT 1"))
        logger.info("SQLite schema migrated successfully for Phase 4 ML risk fields.")


def _database_status() -> str:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            existing_tables = set(inspect(connection).get_table_names())
    except SQLAlchemyError:
        logger.exception("Database readiness check failed.")
        return "unavailable"

    missing_tables = set(Base.metadata.tables) - existing_tables
    if missing_tables:
        logger.error("Database readiness check found missing application tables.")
        return "schema_incomplete"
    return "available"


def _provision_bootstrap_admin() -> None:
    email = settings.BOOTSTRAP_ADMIN_EMAIL
    password = settings.BOOTSTRAP_ADMIN_PASSWORD
    if email is None or password is None:
        return

    db = SessionLocal()
    try:
        if db.query(User).filter(User.role == "admin").first():
            return
        if db.query(User).filter(User.email == str(email)).first():
            raise RuntimeError("Bootstrap administrator email is already assigned to a non-admin account.")

        admin = User(
            email=str(email),
            hashed_password=get_password_hash(password),
            full_name="Return Shield Administrator",
            role="admin",
            is_active=True,
        )
        db.add(admin)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if db.query(User).filter(User.role == "admin").first():
                return
            raise RuntimeError("Could not create the bootstrap administrator account.") from exc
        logger.info("Bootstrap administrator account created.")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context for startup and shutdown routines."""
    if settings.ENVIRONMENT.lower() in {"production", "prod"}:
        logger.info("Production schema must be applied with Alembic before startup.")
    else:
        logger.info("Initializing development database tables...")
        Base.metadata.create_all(bind=engine)
        _migrate_phase4_db_schema()
        logger.info("Database initialized successfully.")

    if _database_status() != "available":
        raise RuntimeError("Required database connection or schema check failed.")

    _provision_bootstrap_admin()

    logger.info("Initializing ML Risk Prediction Model...")
    if not model_service.load_model():
        logger.error("Fraud model is unavailable; readiness checks will fail.")

    try:
        yield
    finally:
        logger.info("Application shutting down.")
        engine.dispose()



app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Return Shield — AI-Powered Return and Refund Fraud Prevention Platform",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ------------------------------------------------------------------------------
# CORS Middleware Configuration
# ------------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------------------
# Global Error Handling Foundation
# ------------------------------------------------------------------------------
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(f"Validation error on {request.method} {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation Error",
            "detail": exc.errors(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled server exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "message": "An unexpected error occurred. Please consult system logs.",
        },
    )


# ------------------------------------------------------------------------------
# Service landing page and health checks
# ------------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    if CUSTOMER_INDEX_FILE.is_file():
        return FileResponse(CUSTOMER_INDEX_FILE)

    return """
    <!doctype html>
    <html lang="en">
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Return Shield API</title>
        <style>
          body { font: 16px system-ui, sans-serif; margin: 0; background: #f3f6fb; color: #172033; }
          main { max-width: 680px; margin: 12vh auto; padding: 32px; background: white; border-radius: 16px; }
          h1 { margin-top: 0; }
          a { color: #1769aa; margin-right: 18px; }
        </style>
      </head>
      <body>
        <main>
          <h1>Return Shield API is online</h1>
          <p>This Render service hosts the API. Explore its endpoints or check service health:</p>
          <p><a href="/docs">API documentation</a><a href="/health">Health</a></p>
          <p>The customer storefront and merchant portal are available together on the Return Shield Dashboard site.</p>
        </main>
      </body>
    </html>
    """


@app.get("/health", tags=["Health"])
def health():
    """
    Primary system health check endpoint.
    Returns status and service identity.
    """
    return {
        "status": "ok",
        "service": "Return Shield API",
    }


@app.get("/ready", tags=["Health"])
def readiness():
    checks = {
        "database": _database_status(),
        "fraud_model": "unavailable",
        "evidence_storage": "unavailable",
    }
    if model_service.is_available():
        checks["fraud_model"] = "available"
    try:
        check_evidence_storage()
        checks["evidence_storage"] = "available"
    except EvidenceStorageError:
        logger.exception("Evidence storage readiness check failed.")

    is_ready = all(value == "available" for value in checks.values())
    return JSONResponse(
        status_code=status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "ready" if is_ready else "not_ready",
            "service": "Return Shield API",
            "checks": checks,
        },
    )


# ------------------------------------------------------------------------------
# API Version 1 Routes
# ------------------------------------------------------------------------------
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

if MERCHANT_STATIC_DIR.is_dir():
    app.mount(
        "/merchant",
        FrontendStaticFiles(directory=MERCHANT_STATIC_DIR, html=True),
        name="merchant-frontend",
    )

if CUSTOMER_STATIC_DIR.is_dir():
    app.mount(
        "/",
        FrontendStaticFiles(directory=CUSTOMER_STATIC_DIR, html=True),
        name="customer-frontend",
    )
