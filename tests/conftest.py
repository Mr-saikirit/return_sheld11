import pytest
from backend.app.database.session import Base, engine
import backend.app.models  # register all models


from sqlalchemy import text


@pytest.fixture(scope="session", autouse=True)
def initialize_test_database():
    """Ensure all tables and Phase 4 columns exist in the SQLite/test database."""
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        try:
            res = conn.execute(text("PRAGMA table_info(risk_assessments)"))
            existing_cols = {row[1] for row in res.fetchall()}
            if existing_cols:
                if "rule_score" not in existing_cols:
                    conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN rule_score INTEGER"))
                if "ml_probability" not in existing_cols:
                    conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN ml_probability REAL"))
                if "ml_score" not in existing_cols:
                    conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN ml_score INTEGER"))
                if "ml_available" not in existing_cols:
                    conn.execute(text("ALTER TABLE risk_assessments ADD COLUMN ml_available BOOLEAN DEFAULT 1"))
                conn.commit()

            res_ret = conn.execute(text("PRAGMA table_info(return_requests)"))
            existing_ret_cols = {row[1] for row in res_ret.fetchall()}
            if existing_ret_cols and "customer_message" not in existing_ret_cols:
                conn.execute(text("ALTER TABLE return_requests ADD COLUMN customer_message TEXT"))
                conn.commit()
        except Exception:
            pass
    yield

