from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import create_app
from app.scripts.seed_demo import seed_database


def _build_test_client() -> TestClient:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_database(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_public_offers_history_and_basket_flow() -> None:
    client = _build_test_client()

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    markets = client.get("/api/v1/supermarkets")
    assert markets.status_code == 200
    assert len(markets.json()) == 5

    offers = client.get("/api/v1/offers")
    assert offers.status_code == 200
    offers_data = offers.json()
    assert len(offers_data) >= 15

    products = client.get("/api/v1/products")
    assert products.status_code == 200
    prod_list = products.json()
    assert len(prod_list) >= 10

    first_prod_id = prod_list[0]["id"]
    history = client.get(f"/api/v1/products/{first_prod_id}/history")
    assert history.status_code == 200
    hist_data = history.json()
    assert len(hist_data["price_timeline"]) >= 3

    basket = client.post(
        "/api/v1/basket/optimize",
        json={"items": [{"product_id": p["id"], "quantity": 1} for p in prod_list[:4]]},
    )
    assert basket.status_code == 200
    assert basket.json()["total_items_requested"] == 4


def test_admin_auth_and_review_queue_resolution() -> None:
    client = _build_test_client()

    # Protected route rejects unauthenticated access
    unauth = client.get("/api/v1/admin/review-queue")
    assert unauth.status_code == 401

    login = client.post("/api/v1/admin/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    queue = client.get("/api/v1/admin/review-queue", headers=headers)
    assert queue.status_code == 200
    items = queue.json()
    assert len(items) == 1
    assert items[0]["suggested_product_raw_title"] is not None
    assert items[0]["suggested_product_supermarket_name"] is not None

    offer_id = items[0]["offer_id"]
    resolve = client.post(
        f"/api/v1/admin/review-queue/{offer_id}/resolve",
        headers=headers,
        json={"action": "create_new_product", "canonical_name": "Café Torrado e Moído Tradicional"},
    )
    assert resolve.status_code == 200
    assert resolve.json()["status"] == "approved"

    queue_after = client.get("/api/v1/admin/review-queue", headers=headers)
    assert queue_after.status_code == 200
    assert len(queue_after.json()) == 0


def test_admin_clear_demo_data() -> None:
    client = _build_test_client()
    login = client.post("/api/v1/admin/login", json={"username": "admin", "password": "admin123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Remove only synthetic past weeks ('seed') -> today's offers remain
    res_hist = client.post("/api/v1/admin/maintenance/clear-demo?scope=synthetic_history", headers=headers)
    assert res_hist.status_code == 200
    assert res_hist.json()["deleted_flyers"] > 0

    offers_after_hist = client.get("/api/v1/offers").json()
    assert len(offers_after_hist) >= 15

    # Remove all demo offers/flyers -> supermarkets stay registered for real uploads
    res_all = client.post("/api/v1/admin/maintenance/clear-demo?scope=all_offers", headers=headers)
    assert res_all.status_code == 200
    assert client.get("/api/v1/offers").json() == []
    assert len(client.get("/api/v1/supermarkets").json()) == 5
