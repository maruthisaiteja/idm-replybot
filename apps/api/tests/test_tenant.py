import uuid
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from src.core.database import Base
from src.core.tenant import (
    tenant_context,
    get_current_tenant_id,
    require_current_tenant_id,
    TenantRequiredError,
    TenantAccessDeniedError,
)
from src.core.repository import BaseRepository
from src.models import (
    Agency,
    Tenant,
    Location,
    GoogleConnection,
    Review,
    ReviewStatus,
)

@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(bind=engine)
    session = SessionFactory()
    try:
        yield session
    finally:
        session.close()

def test_tenant_context_manager():
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()

    assert get_current_tenant_id() is None
    with pytest.raises(TenantRequiredError):
        require_current_tenant_id()

    with tenant_context(tenant_a):
        assert get_current_tenant_id() == tenant_a
        assert require_current_tenant_id() == tenant_a

        with tenant_context(tenant_b):
            assert get_current_tenant_id() == tenant_b

        assert get_current_tenant_id() == tenant_a

    assert get_current_tenant_id() is None

def test_repository_tenant_isolation(db_session: Session):
    agency = Agency(name="Apex Digital", slug="apex-digital")
    db_session.add(agency)
    db_session.commit()

    tenant_1 = Tenant(agency_id=agency.id, name="Client One", slug="client-1")
    tenant_2 = Tenant(agency_id=agency.id, name="Client Two", slug="client-2")
    db_session.add_all([tenant_1, tenant_2])
    db_session.commit()

    conn_1 = GoogleConnection(
        tenant_id=tenant_1.id,
        google_account_id="accounts/101",
        account_email="c1@example.com",
        encrypted_access_token="tok1",
        encrypted_refresh_token="ref1",
    )
    conn_2 = GoogleConnection(
        tenant_id=tenant_2.id,
        google_account_id="accounts/102",
        account_email="c2@example.com",
        encrypted_access_token="tok2",
        encrypted_refresh_token="ref2",
    )
    db_session.add_all([conn_1, conn_2])
    db_session.commit()

    loc_repo = BaseRepository(Location)

    # Creating under tenant_1
    with tenant_context(tenant_1.id):
        loc1 = loc_repo.create(
            db_session,
            {
                "google_connection_id": conn_1.id,
                "google_location_id": "accounts/101/locations/loc-1",
                "name": "Location 1",
            },
        )
        assert loc1.tenant_id == tenant_1.id

    # Creating under tenant_2
    with tenant_context(tenant_2.id):
        loc2 = loc_repo.create(
            db_session,
            {
                "google_connection_id": conn_2.id,
                "google_location_id": "accounts/102/locations/loc-2",
                "name": "Location 2",
            },
        )
        assert loc2.tenant_id == tenant_2.id

    # Querying under tenant_1: should ONLY see loc1
    with tenant_context(tenant_1.id):
        results = loc_repo.list(db_session)
        assert len(results) == 1
        assert results[0].id == loc1.id

        # Querying loc2 directly under tenant_1 must return None
        assert loc_repo.get(db_session, loc2.id) is None

    # Querying under tenant_2: should ONLY see loc2
    with tenant_context(tenant_2.id):
        results = loc_repo.list(db_session)
        assert len(results) == 1
        assert results[0].id == loc2.id
        assert loc_repo.get(db_session, loc1.id) is None

    # System bypass queries can view all
    all_locs = loc_repo.list(db_session, system_bypass=True)
    assert len(all_locs) == 2

def test_tenant_cross_access_denied(db_session: Session):
    agency = Agency(name="Apex Digital 2", slug="apex-digital-2")
    db_session.add(agency)
    db_session.commit()

    tenant_1 = Tenant(agency_id=agency.id, name="Client A", slug="client-a")
    tenant_2 = Tenant(agency_id=agency.id, name="Client B", slug="client-b")
    db_session.add_all([tenant_1, tenant_2])
    db_session.commit()

    conn_1 = GoogleConnection(
        tenant_id=tenant_1.id,
        google_account_id="accounts/101",
        account_email="c1@example.com",
        encrypted_access_token="tok1",
        encrypted_refresh_token="ref1",
    )
    db_session.add(conn_1)
    db_session.commit()

    loc_repo = BaseRepository(Location)
    with tenant_context(tenant_1.id):
        with pytest.raises(TenantAccessDeniedError):
            # Attempting to insert a row tagged with tenant_2 while active tenant is tenant_1
            loc_repo.create(
                db_session,
                {
                    "tenant_id": tenant_2.id,
                    "google_connection_id": conn_1.id,
                    "google_location_id": "accounts/101/locations/loc-x",
                    "name": "Location Malicious",
                },
            )
