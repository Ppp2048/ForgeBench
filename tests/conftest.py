"""Shared fixtures: a small polyglot git repository with known facts."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

POLYGLOT: dict[str, str] = {
    ".gitignore": "ignored/\n*.log\n",
    "ignored/secret.py": "x = 1\n",
    "data.bin": "\0\1\2binary",
    "pyproject.toml": """[project]
name = "polyapp"
version = "0.1.0"
dependencies = ["fastapi>=0.110", "sqlalchemy>=2.0", "requests"]

[dependency-groups]
dev = ["pytest>=8"]

[project.scripts]
polyapp = "app.cli:main"

[tool.pytest.ini_options]
testpaths = ["tests"]
""",
    "app/__init__.py": "",
    "app/config.py": '''class Settings:
    API_PREFIX: str = "/api/v1"


settings = Settings()
''',
    "app/main.py": '''from fastapi import FastAPI

from app.api import router
from app.config import settings

app = FastAPI()
app.include_router(router, prefix=settings.API_PREFIX)
''',
    "app/deps.py": '''def get_current_user():
    return {"id": 1}
''',
    "app/api.py": '''from fastapi import APIRouter, Depends

from app.deps import get_current_user
from app.models import Item
from app import service

router = APIRouter(prefix="/items")


@router.get("/{item_id}", response_model=Item)
def read_item(item_id: int, user=Depends(get_current_user)):
    return service.load(item_id)


@router.post("/")
def create_item(item: Item):
    return service.save(item)


@router.get("/health")
def health():
    return {"ok": True}
''',
    "app/models.py": '''from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Owner(Base):
    __tablename__ = "owners"
    id = Column(Integer, primary_key=True)
    items = relationship("Item", back_populates="owner")


class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True)
    name = Column(String(50))
    owner_id = Column(Integer, ForeignKey("owners.id"))
    owner = relationship("Owner", back_populates="items")
''',
    "app/service.py": '''import requests

from .models import Item


class Base:
    def describe(self):
        return "base"


class Store(Base):
    def put(self, item):
        return self.describe() + str(item)


def load(item_id):
    helper = _normalise(item_id)
    return Item(id=helper)


def save(item):
    requests.post("https://example.invalid/items", json={})
    return Store().put(item)


def _normalise(x):
    return int(x)
''',
    "app/cycle_a.py": "from app import cycle_b\n\n\ndef a():\n    return cycle_b.b()\n",
    "app/cycle_b.py": "from app import cycle_a\n\n\ndef b():\n    return cycle_a\n",
    "app/broken.py": "def ok():\n    return 1\n\ndef broken(:\n    pass\n",
    "app/alembic/versions/001_init.py": 'revision = "aaa111"\ndown_revision = None\n',
    "app/alembic/versions/002_more.py": 'revision = "bbb222"\ndown_revision = "aaa111"\n',
    "tests/conftest.py": '''import pytest


@pytest.fixture
def client():
    return object()
''',
    "tests/test_api.py": '''from app import service
from app.api import health


def test_health():
    assert health() == {"ok": True}


def test_load(client):
    assert service.load(3)


class TestStore:
    def test_put(self):
        assert service.Store().put(1)
''',
    "web/package.json": """{
  "name": "web",
  "version": "1.0.0",
  "scripts": {"test": "jest", "start": "node dist/server.js"},
  "dependencies": {"express": "^4.19.0", "typeorm": "^0.3.0"},
  "devDependencies": {"jest": "^29.0.0", "typescript": "^5.4.0"}
}
""",
    "web/tsconfig.json": """{
  // comments are allowed in tsconfig
  "compilerOptions": {"baseUrl": ".", "paths": {"@lib/*": ["src/lib/*"]},},
}
""",
    "web/src/lib/format.ts": "export function format(x: number): string { return `${x}`; }\n",
    "web/src/lib/index.ts": "export * from './format';\n",
    "web/src/users.ts": """import { Router } from "express";
import { format } from "@lib/format";

export const router = Router();

export function requireAuth(req: any, res: any, next: any) { next(); }

router.get("/:id", requireAuth, (req, res) => res.json(format(1)));
""",
    "web/src/server.ts": """import express from "express";
import { router as users } from "./users";
import { format } from "./lib";

const app = express();
app.use("/users", users);
app.get("/health", (req, res) => res.send(format(2)));
app.listen(3000);
""",
    "web/src/user.entity.ts": """import { Entity, Column, PrimaryGeneratedColumn, ManyToOne } from "typeorm";

@Entity("app_users")
export class User {
  @PrimaryGeneratedColumn() id: number;
  @Column() name: string;
  @ManyToOne(() => Team, (t) => t.users) team: Team;
}

@Entity()
export class Team {
  @PrimaryGeneratedColumn() id: number;
}
""",
    "web/src/server.test.ts": """import { format } from "./lib/format";

describe("format", () => {
  beforeEach(() => {});
  it("formats numbers", () => { expect(format(1)).toBe("1"); });
  test.each([1, 2])("formats %d", (n) => { expect(format(n)).toBeDefined(); });
});
""",
    "java/pom.xml": """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.ex</groupId>
  <artifactId>clinic</artifactId>
  <version>1.0</version>
  <properties><boot.version>3.3.0</boot.version></properties>
  <dependencies>
    <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-web</artifactId><version>${boot.version}</version></dependency>
    <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-data-jpa</artifactId></dependency>
    <dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId><scope>test</scope></dependency>
  </dependencies>
</project>
""",
    "java/src/main/java/com/ex/Owner.java": """package com.ex;

import jakarta.persistence.*;
import java.util.List;

@Entity
@Table(name = "owners")
public class Owner {
  @Id private Integer id;
  @Column(name = "last_name") private String lastName;
  @OneToMany(mappedBy = "owner") private List<Pet> pets;
  public String getLastName() { return lastName; }
}
""",
    "java/src/main/java/com/ex/Pet.java": """package com.ex;

import jakarta.persistence.*;

@Entity
public class Pet {
  @Id private Integer id;
  @ManyToOne private Owner owner;
}
""",
    "java/src/main/java/com/ex/OwnerRepository.java": """package com.ex;

public interface OwnerRepository {
  Owner findById(Integer id);
}
""",
    "java/src/main/java/com/ex/OwnerService.java": """package com.ex;

import org.springframework.stereotype.Service;

@Service
public class OwnerService {
  private final OwnerRepository owners;
  public OwnerService(OwnerRepository owners) { this.owners = owners; }
  public String name(Integer id) { Owner o = owners.findById(id); return o.getLastName(); }
}
""",
    "java/src/main/java/com/ex/OwnerController.java": """package com.ex;

import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;

@RestController
@RequestMapping("/owners")
public class OwnerController {
  private final OwnerService service;
  public OwnerController(OwnerService service) { this.service = service; }

  @GetMapping("/{id}")
  public String show(@PathVariable Integer id) { return service.name(id); }

  @PostMapping
  @PreAuthorize("hasRole('ADMIN')")
  public Owner create(@RequestBody Owner owner) { return owner; }

  public static void main(String[] args) { new OwnerController(null); }
}
""",
    "java/src/test/java/com/ex/OwnerControllerTest.java": """package com.ex;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OwnerControllerTest {
  @BeforeEach void setUp() {}
  @Test void showsOwner() { new OwnerController(null).show(1); }
}
""",
}


def _git(cwd: Path, *args: str) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
               GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
    return subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=cwd, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode("utf-8"))


@pytest.fixture(scope="session")
def polyglot_repo(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("polyglot")
    write_tree(root, POLYGLOT)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "add", "-f", "ignored/secret.py")  # tracked but matched by an explicit --exclude in a test
    _git(root, "commit", "-q", "-m", "initial")
    return root


@pytest.fixture
def git():
    return _git
