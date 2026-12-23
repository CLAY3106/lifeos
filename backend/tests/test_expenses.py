from datetime import date, datetime, timezone

import app.services.expenses_service as expenses_service


class _FrozenClock:
    """Stands in for the datetime class so get_period_bounds sees a fixed UTC time."""

    current: datetime | None = None

    @classmethod
    def now(cls, tz=None):
        return cls.current


def test_month_bounds_use_utc_date_at_month_boundary(monkeypatch):
    # 23:30 UTC on Jan 31 is already Feb 1 in UTC+9 (JST).
    # spent_at is stored in UTC, so the month bounds must follow the UTC date
    # or a Jan 31 evening expense falls outside the current month on a JST host.
    _FrozenClock.current = datetime(2026, 1, 31, 23, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(expenses_service, "datetime", _FrozenClock)

    start, end = expenses_service.get_period_bounds("month")

    assert start == date(2026, 1, 1)
    assert end == date(2026, 2, 1)


def test_month_bounds_rollover_just_after_utc_midnight(monkeypatch):
    _FrozenClock.current = datetime(2026, 2, 1, 0, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(expenses_service, "datetime", _FrozenClock)

    start, end = expenses_service.get_period_bounds("month")

    assert start == date(2026, 2, 1)
    assert end == date(2026, 3, 1)


def test_create_expense(client, demo_user, auth_headers):
    response = client.post(
        "/expenses",
        json={
            "amount": 12.50,
            "category": "food",
            "note": "Lunch",
        },
        **auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["amount"] == 12.50
    assert data["category"] == "food"
    assert data["note"] == "Lunch"


def test_get_expenses(client, demo_user, auth_headers):
    client.post(
        "/expenses",
        json={"amount": 25.00, "category": "transport"},
        **auth_headers,
    )
    response = client.get("/expenses", **auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "expenses" in data
    assert "monthly_budget" in data
    assert len(data["expenses"]) >= 1


def test_update_expense(client, demo_user, auth_headers):
    create = client.post(
        "/expenses",
        json={"amount": 10.00, "category": "other"},
        **auth_headers,
    )
    expense_id = create.json()["id"]

    response = client.patch(
        f"/expenses/{expense_id}",
        json={"note": "Updated note"},
        **auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["note"] == "Updated note"


def test_delete_expense(client, demo_user, auth_headers):
    create = client.post(
        "/expenses",
        json={"amount": 5.00, "category": "food"},
        **auth_headers,
    )
    expense_id = create.json()["id"]

    response = client.delete(f"/expenses/{expense_id}", **auth_headers)
    assert response.status_code == 200

    response = client.get("/expenses", **auth_headers)
    ids = [e["id"] for e in response.json()["expenses"]]
    assert expense_id not in ids


def test_delete_nonexistent_expense(client, demo_user, auth_headers):
    fake_id = "00000000-0000-0000-0000-000000000000"
    response = client.delete(f"/expenses/{fake_id}", **auth_headers)
    assert response.status_code == 404
