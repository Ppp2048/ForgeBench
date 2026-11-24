"""A small FastAPI/SQLModel app with known gaps, used to test feature discovery.

Known facts the tests rely on:
* Order has list/read/create/update but no delete; its list has no pagination and no filter.
* User has full CRUD, an email column, an email-uniqueness rule (400 "already exists"), and an email
  sender (app/utils.py send_email) that tests replace with a test double (patch).
* Order belongs to User (owner_id / owner); schema changes use alembic.
"""

SHOP: dict[str, str] = {
    "pyproject.toml": """[project]
name = "shop"
version = "0.1.0"
dependencies = ["fastapi>=0.110", "sqlmodel>=0.0.16", "emails>=0.6"]

[dependency-groups]
dev = ["pytest>=8"]
""",
    "app/__init__.py": "",
    "app/core/__init__.py": "",
    "app/core/config.py": '''class Settings:
    API_V1_STR: str = "/api/v1"
    EMAILS_ENABLED: bool = True


settings = Settings()
''',
    "app/models.py": '''from datetime import datetime

from sqlmodel import Field, Relationship, SQLModel


class UserBase(SQLModel):
    email: str = Field(unique=True, index=True, max_length=255)
    full_name: str | None = Field(default=None, max_length=255)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=40)


class UserUpdate(UserBase):
    email: str | None = Field(default=None, max_length=255)


class User(UserBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(default=None)
    orders: list["Order"] = Relationship(back_populates="owner")


class UserPublic(UserBase):
    id: int


class OrderBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


class OrderCreate(OrderBase):
    pass


class OrderUpdate(OrderBase):
    title: str | None = Field(default=None, min_length=1, max_length=255)


class Order(OrderBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime | None = Field(default=None)
    owner_id: int = Field(foreign_key="user.id", nullable=False)
    owner: User | None = Relationship(back_populates="orders")


class OrderPublic(OrderBase):
    id: int
    owner_id: int
''',
    "app/crud.py": '''from sqlmodel import Session, select

from app.models import Order, OrderCreate, User, UserCreate


def create_user(*, session: Session, user_create: UserCreate) -> User:
    db_obj = User.model_validate(user_create, update={"hashed_password": user_create.password + "!"})
    session.add(db_obj)
    session.commit()
    return db_obj


def get_user_by_email(*, session: Session, email: str) -> User | None:
    return session.exec(select(User).where(User.email == email)).first()


def create_order(*, session: Session, order_in: OrderCreate, owner_id: int) -> Order:
    db_obj = Order.model_validate(order_in, update={"owner_id": owner_id})
    session.add(db_obj)
    session.commit()
    return db_obj
''',
    "app/utils.py": '''import emails

from app.core.config import settings


def send_email(*, email_to: str, subject: str, html_content: str) -> None:
    message = emails.html(subject=subject, html=html_content)
    message.send(to=email_to)


def generate_new_account_email(email_to: str, username: str) -> str:
    return f"<p>Welcome {username} ({email_to})</p>"
''',
    "app/api/__init__.py": "",
    "app/api/deps.py": '''def get_db():
    yield None


def get_current_user():
    return None


def get_current_active_superuser():
    return None
''',
    "app/api/routes/__init__.py": "",
    "app/api/routes/orders.py": '''from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app import crud
from app.api.deps import get_current_user, get_db
from app.models import Order, OrderCreate, OrderPublic, OrderUpdate

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/", response_model=list[OrderPublic])
def read_orders(session: Session = Depends(get_db), current_user=Depends(get_current_user)):
    statement = select(Order).where(Order.owner_id == current_user.id)
    return session.exec(statement).all()


@router.get("/{id}", response_model=OrderPublic)
def read_order(id: int, session: Session = Depends(get_db), current_user=Depends(get_current_user)):
    order = session.get(Order, id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return order


@router.post("/", response_model=OrderPublic)
def create_order(order_in: OrderCreate, session: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.create_order(session=session, order_in=order_in, owner_id=current_user.id)


@router.put("/{id}", response_model=OrderPublic)
def update_order(id: int, order_in: OrderUpdate, session: Session = Depends(get_db),
                 current_user=Depends(get_current_user)):
    order = session.get(Order, id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    order.sqlmodel_update(order_in.model_dump(exclude_unset=True))
    session.add(order)
    session.commit()
    return order
''',
    "app/api/routes/users.py": '''from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app import crud
from app.api.deps import get_current_active_superuser, get_db
from app.models import User, UserCreate, UserPublic, UserUpdate
from app.utils import generate_new_account_email, send_email

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/", dependencies=[Depends(get_current_active_superuser)], response_model=list[UserPublic])
def read_users(session: Session = Depends(get_db), skip: int = 0, limit: int = 100):
    return session.exec(select(User).offset(skip).limit(limit)).all()


@router.post("/", dependencies=[Depends(get_current_active_superuser)], response_model=UserPublic)
def create_user(user_in: UserCreate, session: Session = Depends(get_db)):
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(status_code=400, detail="The user with this email already exists in the system.")
    user = crud.create_user(session=session, user_create=user_in)
    send_email(email_to=user_in.email, subject="Welcome", html_content=generate_new_account_email(user_in.email, user_in.email))
    return user


@router.get("/{user_id}", response_model=UserPublic)
def read_user_by_id(user_id: int, session: Session = Depends(get_db)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/{user_id}", dependencies=[Depends(get_current_active_superuser)], response_model=UserPublic)
def update_user(user_id: int, user_in: UserUpdate, session: Session = Depends(get_db)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="The user with this id does not exist in the system")
    user.sqlmodel_update(user_in.model_dump(exclude_unset=True))
    session.add(user)
    session.commit()
    return user


@router.delete("/{user_id}", dependencies=[Depends(get_current_active_superuser)])
def delete_user(user_id: int, session: Session = Depends(get_db)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    session.delete(user)
    session.commit()
    return {"message": "User deleted successfully"}
''',
    "app/api/main.py": '''from fastapi import APIRouter

from app.api.routes import orders, users

api_router = APIRouter()
api_router.include_router(orders.router)
api_router.include_router(users.router)
''',
    "app/main.py": '''from fastapi import FastAPI

from app.api.main import api_router
from app.core.config import settings

app = FastAPI()
app.include_router(api_router, prefix=settings.API_V1_STR)
''',
    "app/alembic/env.py": "from alembic import context\n",
    "app/alembic/versions/0001_init.py": 'revision = "0001aaaa"\ndown_revision = None\n\n\ndef upgrade():\n    pass\n',
    "tests/__init__.py": "",
    "tests/conftest.py": '''import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    yield None
''',
    "tests/api/__init__.py": "",
    "tests/api/test_orders.py": '''from app.core.config import settings


def test_read_orders(client):
    r = client.get(f"{settings.API_V1_STR}/orders/")
    assert r.status_code == 200


def test_read_order_not_found(client):
    r = client.get(f"{settings.API_V1_STR}/orders/999")
    assert r.status_code == 404


def test_create_order(client):
    r = client.post(f"{settings.API_V1_STR}/orders/", json={"title": "a"})
    assert r.status_code == 200


def test_update_order(client):
    r = client.put(f"{settings.API_V1_STR}/orders/1", json={"title": "b"})
    assert r.status_code in (200, 404)
''',
    "tests/api/test_users.py": '''from unittest.mock import patch

from app.core.config import settings


def test_create_user_sends_email(client):
    with patch("app.utils.send_email", return_value=None):
        r = client.post(f"{settings.API_V1_STR}/users/", json={"email": "a@example.invalid", "password": "x" * 8})
    assert r.status_code == 200


def test_read_users(client):
    r = client.get(f"{settings.API_V1_STR}/users/")
    assert r.status_code == 200


def test_delete_user(client):
    r = client.delete(f"{settings.API_V1_STR}/users/1")
    assert r.status_code in (200, 404)
''',
}

LIBRARY: dict[str, str] = {
    "pyproject.toml": '[project]\nname = "tinylib"\nversion = "1.0"\n',
    "tinylib/__init__.py": "from .core import chunked\n",
    "tinylib/core.py": '''def chunked(xs, n):
    """Split xs into lists of length n."""
    return [xs[i:i + n] for i in range(0, len(xs), n)]
''',
    "tests/test_core.py": '''from tinylib import chunked


def test_chunked():
    assert chunked([1, 2, 3], 2) == [[1, 2], [3]]
''',
}
