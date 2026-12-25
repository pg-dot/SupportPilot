import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

LoginAs = Callable[..., TestClient]
TICKET = {"subject": "Late order", "body": "My order SK-1001 has not arrived."}


def test_customer_a_gets_404_for_customer_b_ticket(login_as: LoginAs) -> None:
    """Week 1 exit test."""
    asha, ravi = login_as("asha@example.com"), login_as("ravi@example.com")
    created = asha.post("/tickets", json=TICKET)
    assert created.status_code == 201
    url = f"/tickets/{created.json()['id']}"
    assert asha.get(url).json() == created.json()

    not_his = ravi.get(url)
    missing = ravi.get(f"/tickets/{uuid.uuid4()}")
    assert not_his.status_code == missing.status_code == 404
    assert not_his.json() == missing.json()


@pytest.mark.parametrize("role", ["agent", "admin"])
def test_staff_read_only_their_own_shop(login_as: LoginAs, role: str) -> None:
    url = f"/tickets/{login_as('asha@example.com').post('/tickets', json=TICKET).json()['id']}"
    staff = login_as("staff@example.com", role=role)
    assert staff.get(url).status_code == 200
    assert staff.post("/tickets", json=TICKET).status_code == 403
    other_shop = login_as("other@example.com", role=role, tenant_id="othershop")
    assert other_shop.get(url).status_code == 404


def test_login_is_needed(client: TestClient) -> None:
    assert client.post("/tickets", json=TICKET).status_code == 401
    assert client.get(f"/tickets/{uuid.uuid4()}").status_code == 401


@pytest.mark.parametrize(
    "changes",
    [{"subject": "   "}, {"body": ""}, {"body": "x" * 5001}, {"body": "a\x00b"},
     {"created_by": str(uuid.uuid4())}],
)  # fmt: skip
def test_bad_tickets_are_refused(login_as: LoginAs, changes: dict[str, str]) -> None:
    reply = login_as("asha@example.com").post("/tickets", json={**TICKET, **changes})
    assert reply.status_code == 422
