from backend.app.database.session import Base, engine, SessionLocal
from backend.app.models.user import User
from backend.app.models.product import Product
from backend.app.models.order import Order
from backend.app.models.return_request import ReturnRequest
from backend.app.models.risk_assessment import RiskAssessment
from backend.app.models.evidence import EvidenceFile
from backend.app.models.api_key import ApiKey


def test_database_table_declarations():
    """Verify all required entities have been registered on the metadata."""
    registered_tables = Base.metadata.tables.keys()
    expected_tables = [
        "users",
        "customer_profiles",
        "merchant_profiles",
        "products",
        "orders",
        "order_items",
        "return_requests",
        "risk_assessments",
        "evidence_files",
        "api_keys",
    ]
    for table in expected_tables:
        assert table in registered_tables, f"Table '{table}' not declared in Base.metadata"


def test_database_connection_and_session():
    """Verify session can connect and query without error."""
    db = SessionLocal()
    try:
        count = db.query(User).count()
        assert isinstance(count, int)
    finally:
        db.close()
