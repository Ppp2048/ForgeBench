import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.models import Item, ItemCreate
from tests.utils.user import create_random_user

URL = f"{settings.API_V1_STR}/items/"


def _token() -> str:
    return uuid.uuid4().hex[:10]


def _make(db: Session, value: str, owner_id: uuid.UUID) -> Item:
    return crud.create_item(
        session=db, item_in=ItemCreate(title=value), owner_id=owner_id
    )


def _ids(response) -> list[str]:
    return [row["id"] for row in response.json()["data"]]


def test_title_filter_is_case_insensitive_substring(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
    owner = create_random_user(db)
    a = _make(db, f"report{tok}alpha", owner.id)
    b = _make(db, f"REPORT{tok.upper()}beta", owner.id)
    _make(db, f"unrelated{_token()}", owner.id)
    r = client.get(
        URL, headers=superuser_token_headers, params={"title": f"Report{tok}"}
    )
    assert r.status_code == 200
    assert sorted(_ids(r)) == sorted([str(a.id), str(b.id)])
    assert r.json()["count"] == 2


def test_title_filter_without_match_returns_empty_page(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    owner = create_random_user(db)
    _make(db, f"present{_token()}", owner.id)
    r = client.get(
        URL, headers=superuser_token_headers, params={"title": f"absent{_token()}"}
    )
    assert r.status_code == 200
    assert r.json() == {"data": [], "count": 0}


def test_empty_or_missing_title_returns_unfiltered_list(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    owner = create_random_user(db)
    _make(db, f"listed{_token()}", owner.id)
    plain = client.get(URL, headers=superuser_token_headers, params={"limit": 1000})
    empty = client.get(
        URL, headers=superuser_token_headers, params={"title": "", "limit": 1000}
    )
    assert plain.status_code == 200
    assert empty.status_code == 200
    assert empty.json() == plain.json()
    assert plain.json()["count"] >= 1


def test_title_filter_applies_to_count_and_paging(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
    owner = create_random_user(db)
    first = _make(db, f"page{tok}one", owner.id)
    second = _make(db, f"page{tok}two", owner.id)
    third = _make(db, f"page{tok}three", owner.id)
    r1 = client.get(
        URL,
        headers=superuser_token_headers,
        params={"title": tok, "skip": 0, "limit": 2},
    )
    r2 = client.get(
        URL,
        headers=superuser_token_headers,
        params={"title": tok, "skip": 2, "limit": 2},
    )
    assert r1.status_code == 200
    assert r1.json()["count"] == 3
    assert r2.json()["count"] == 3
    assert _ids(r1) + _ids(r2) == [str(third.id), str(second.id), str(first.id)]


def test_title_filter_treats_percent_and_underscore_literally(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
    owner = create_random_user(db)
    under = _make(db, f"a_b{tok}", owner.id)
    _make(db, f"axb{tok}", owner.id)
    r = client.get(URL, headers=superuser_token_headers, params={"title": f"a_b{tok}"})
    assert _ids(r) == [str(under.id)]
    assert r.json()["count"] == 1
    percent = _make(db, f"100%{tok}", owner.id)
    _make(db, f"100x{tok}", owner.id)
    r = client.get(URL, headers=superuser_token_headers, params={"title": f"100%{tok}"})
    assert _ids(r) == [str(percent.id)]
    assert r.json()["count"] == 1


def test_filter_keeps_owner_scoping(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
    me = crud.get_user_by_email(session=db, email=settings.EMAIL_TEST_USER)
    assert me is not None
    other = create_random_user(db)
    mine = _make(db, f"SHARED_{tok.upper()}mine", me.id)
    _make(db, f"sharedx{tok}mine", me.id)
    _make(db, f"other{_token()}", me.id)
    _make(db, f"shared_{tok}theirs", other.id)
    r = client.get(
        URL, headers=normal_user_token_headers, params={"title": f"shared_{tok}"}
    )
    assert r.status_code == 200
    assert _ids(r) == [str(mine.id)]
    assert r.json()["count"] == 1
