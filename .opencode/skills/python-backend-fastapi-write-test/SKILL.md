---
name: python-backend-fastapi-write-test
description: Writing pytest tests for the project backend (TDD RED phase). Use when writing tests in `backend/tests/` — usecase, API and entity test patterns, project fixtures, mocking external services.
---

# Writing backend tests

## Context

- Backend — FastAPI + SQLAlchemy 2.0 async + PostgreSQL.
- Tests in `backend/tests/` mirroring the code structure (`tests/test_api/`, `tests/test_usecase/`, `tests/test_entity/`).
- Tests are written **BEFORE** the implementation (TDD RED phase). Phases RED → (agent `backend`) GREEN → REFACTOR.

## What to test

- **Usecase** (business logic): filters, pagination, soft delete, validation/limits, errors (`ValueError`), RBAC/IDOR at the logic level. We call `execute` directly; a single test checks both the output and the DB changes.
- **API** (integration via the client): three slices per endpoint — status codes (`test_status`), response structure per schema (`test_output`), real DB changes (`test_db`).
- **Entity** (domain object business logic in `apps/<entity>/entity.py`): cover **all possible variants** in each entity method — happy path and every branch that raises `ValueError`. Test **how and when** `ValueError` is raised: wrong value type, length boundaries, format/forbidden characters, non-bool flags. These are pure unit tests: DB/fixtures/mocks are not needed.

## Where to place

```
backend/tests/
├── conftest.py                 # fixtures and hooks (shared)
├── test_api/v1/
│   ├── auth/                   # registration, login, refresh
│   ├── other_handlers/         # other endpoints
│   └── user/                   # user CRUD, /me/
│       └── create/             # 3 files per endpoint:
│           ├── test_status.py      #   all status codes
│           ├── test_output.py      #   response structure
│           └── test_db_verify.py   #   real DB changes
├── test_usecase/               # usecase tests
│   └── user/test_create_user.py  # reference: direct execute, output + DB
└── test_entity/                # entity business-logic tests (pure unit tests, no DB)
    └── user/test_validate.py   # reference: all User validation variants
```

## Fixtures

Defined in `backend/tests/conftest.py`. The client makes requests as `async_client` (ASGITransport). Use fixtures by name, do NOT duplicate their definitions in test files:

| Fixture | What it provides |
|---|---|
| `init_data` | automatically adds test entities (admin user + seeds per the product spec) |
| `client_admin` | authorized client (user with admin role) |
| `client_default` | authorized client (regular user) |
| `client_anonym` | unauthorized client |
| `mock_db_conn_session` | mock DB session (autouse, intercepts `db_conn_session`) |
| `mock_redis` | fakeredis (autouse, replaces the redis singleton) |
| `refresh_db` | recreates the test DB schema before each test (autouse) |

`mock_db_conn_session` and `mock_redis` are **autouse**, no need to pass them explicitly in test signatures. They are disabled locally via `@pytest.mark.parametrize`/marks if the test checks the session/redis itself.

## Pattern: usecase test

Call the usecase directly — `await <UseCase>().execute(...)`, without clients/endpoints.
The DB and redis are already replaced by autouse fixtures (`mock_db_conn_session`, `mock_redis`) —
do not add extra fixtures to signatures (except `init_data`, if pre-seeded records are needed).

Unlike the API triple (`test_status`/`test_output`/`test_db_verify`), separate files
for statuses/response are not needed: **in one test** we check both the `execute` output and the real
DB changes. One file per usecase in `backend/tests/test_usecase/<entity>/test_<usecase>.py`.

Reference: `backend/tests/test_usecase/user/test_create_user.py`.

```python
# backend/tests/test_usecase/user/test_create_user.py (reference)
import pytest

from apps.user.dto import UserInputSchema, UserOutputSchema
from apps.user.repository import UserRepoV1
from apps.user.usecase import CreateUserUseCase, verify_password


async def test_create_user_success():
    """Creating a user with valid data: schema returned and record written to the DB."""
    email = "example@email.com"
    first_name = "John"
    last_name = "Doe"
    raw_password = "my_password"
    input_data = UserInputSchema(
        email=email,
        password=raw_password,
        first_name=first_name,
        last_name=last_name,
    )

    result = await CreateUserUseCase().execute(input_data)

    # execute mutates the DTO: password becomes a hash, so compare against raw_password
    assert isinstance(result, UserOutputSchema)
    assert result.id is not None
    assert result.created_at is not None
    assert result.updated_at is not None
    assert result.email == email
    assert result.first_name == first_name
    assert result.last_name == last_name
    assert result.is_active is True
    assert result.is_admin is False
    assert result.is_verified is False

    db_user = await UserRepoV1().find(id=result.id)
    assert db_user is not None
    assert db_user.id == result.id
    assert db_user.email == email
    assert db_user.first_name == first_name
    assert db_user.last_name == last_name
    assert db_user.is_active is True
    assert db_user.is_admin is False
    assert db_user.is_verified is False
    assert db_user.is_deleted is False
    assert db_user.created_at is not None
    assert db_user.updated_at is not None
    assert db_user.password != raw_password
    assert verify_password(raw_password, db_user.password) is True


async def test_create_user_wrong_email_no_at():
    """Email without @ raises ValueError, no record is created in the DB."""
    email = "exampleemail.com"

    with pytest.raises(ValueError, match="Email must contain @"):
        await CreateUserUseCase().execute(
            UserInputSchema(
                email=email,
                password="my_password",
                first_name="John",
                last_name="Doe",
            )
        )

    assert await UserRepoV1().find(email=email) is None
```

Rules:
- **Output**: type/fields per schema (`UserOutputSchema`), values == inputs, flags and defaults, dates not None.
- **DB**: fetch the object via the repository (`UserRepoV1().find(...)`) and verify the same fields; `is_deleted is False`; dates not None.
- **Password**: in the DB it is a hash — `db_user.password != raw_password` and `verify_password(raw_password, db_user.password) is True`; keep the raw password in a separate variable (execute may mutate the passed DTO).
- **Negative** (`ValueError`): `pytest.raises(ValueError, match="<error text from entity>")`; after it, verify nothing was created in the DB (`find(email=...) is None`). For reachable cases, look at the entity validation (`entity.validate()`).
- Also cover **non-ValueError usecase behavior**: e.g., `CreateUserUseCase` with an already existing email returns the existing user and does not create a new record — test `test_create_user_email_exists(init_data)` with a `count()` check and the password hash unchanged.
- What is already rejected at the DTO/Pydantic level (short password, non-str, etc.) is not duplicated here — that is the entity and API-schema (422) level.
- Test names: `test_<usecase>_<condition>_<expectation>` (`test_create_user_success`, `test_create_user_wrong_email_no_at`).

## Pattern: API test

Each endpoint is covered by three files in `backend/tests/test_api/v1/<entity>/<action>/`:

| File | What we check |
|---|---|
| `test_status.py` | **all reachable status codes** of the endpoint |
| `test_output.py` | **response structure** — all schema fields |
| `test_db_verify.py` | **real DB changes** after the call |

Reference: `backend/tests/test_api/v1/user/create/`.

### test_status.py — all status codes

Cover **all possible variants** under which the endpoint returns 200/201, 400, 401, 403, 422.
One test per status is enough. The test name contains the expected code:
`test_<endpoint>_<client>_<code>` (`test_create_user_admin_201`, `test_create_user_anonym_401`).

- `200`/`201` — success by a client that has the permissions.
- `400` — business error: the usecase raises `ValueError`, the endpoint maps it to 400 (invalid email, etc.).
- `401` — unauthorized (`client_anonym`).
- `403` — authorized but no permissions (`client_default` on an admin-only endpoint).
- `422` — schema validation of the request body.

**Important:** FastAPI executes the permissions dependency (`Depends(is_admin)`/`Depends(is_authenticated)`)
**before** request body validation. On a protected endpoint an anonymous user will get 401 even if the body
is invalid — so 422 and 400 (ValueError → mapping to 400) are tested with a client **with permissions**
(`client_admin` for admin-only endpoints), not `client_anonym`.

```python
# backend/tests/test_api/v1/user/create/test_status.py (reference)
async def test_create_user_admin_201(client_admin, init_data):
    user_data = {
        "email": "example@email.com",
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_admin.post("/api/v1/users/", json=user_data)
    assert response.status_code == 201


async def test_create_user_anonym_401(client_anonym):
    user_data = {
        "email": "example@email.com",
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_anonym.post("/api/v1/users/", json=user_data)
    assert response.status_code == 401


async def test_create_user_default_403(client_default):
    user_data = {
        "email": "example@email.com",
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_default.post("/api/v1/users/", json=user_data)
    assert response.status_code == 403


async def test_create_user_422_no_email(client_admin):
    user_data = {
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_admin.post("/api/v1/users/", json=user_data)
    assert response.status_code == 422


async def test_create_user_400_bad_email(client_admin):
    user_data = {
        "email": "exampleemail.com",
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_admin.post("/api/v1/users/", json=user_data)
    assert response.status_code == 400
```

### test_output.py — response structure

Successful request and parsing `response.json()`. Check **all fields** of the response schema:
values match what was passed, default flags, `created_at`/`updated_at` are filled in,
and secrets do not leak into the response (`response.get("password") is None`).

```python
# backend/tests/test_api/v1/user/create/test_output.py (reference; admin-only → client_admin)
async def test_create_user(client_admin, init_data):
    user_data = {
        "email": "example@email.com",
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_admin.post("/api/v1/users/", json=user_data)
    response = response.json()
    assert response["id"] is not None
    assert response["email"] == user_data["email"]
    assert response["first_name"] == user_data["first_name"]
    assert response["last_name"] == user_data["last_name"]
    assert response["is_active"] is True
    assert response["is_admin"] is False
    assert response["is_verified"] is False
    assert response["created_at"] is not None
    assert response["updated_at"] is not None
    assert response.get("password") is None
```

### test_db_verify.py — real DB changes

After the request, fetch the object from the DB via the repository and verify the **real fields**:
id, passed values, flags, dates. The password is stored in the DB as a hash — checked separately:
`user.password != user_data["password"]` and `verify_password(raw_password, user.password) is True`.

```python
# backend/tests/test_api/v1/user/create/test_db_verify.py (reference; admin-only → client_admin)
from apps.user.repository import UserRepoV1
from apps.user.usecase import verify_password


async def test_create_user(client_admin, init_data):
    user_data = {
        "email": "example@email.com",
        "password": "my_password",
        "first_name": "John",
        "last_name": "Doe",
    }
    response = await client_admin.post("/api/v1/users/", json=user_data)
    repo = UserRepoV1()
    user = await repo.find(id=response.json()["id"])
    assert str(user.id) == response.json()["id"]
    assert user.email == user_data["email"]
    assert user.first_name == user_data["first_name"]
    assert user.last_name == user_data["last_name"]
    assert user.is_active is True
    assert user.is_admin is False
    assert user.is_verified is False
    assert user.created_at is not None
    assert user.updated_at is not None
    assert user.password != user_data["password"]
    assert verify_password("my_password", user.password) is True
```

Rules:
- **Client is chosen by endpoint permissions**: admin-only → `client_admin`, any authorized → `client_default`, public → `client_anonym`. In `test_status`, 401/403 are tested with clients without permissions.
- The success status code in `test_output`/`test_db` is not checked separately (the response structure will fail on its own at 4xx) — `test_status` coverage is enough.
- Password hash and "no secret leaks" — always separate checks (output and db).

## Pattern: entity test

Pure unit tests of the domain object business logic (`apps/<entity>/entity.py`).
Unlike usecase/API tests — **sync plain functions**: no `async`, fixtures,
`init_data`, DB, or mocks; the object is created right in the test.

Reference implementation: `backend/tests/test_entity/user/test_validate.py`.

Rules:
- File: `backend/tests/test_entity/<entity>/test_<method>.py` (+ `__init__.py`) — one file per method/group of entity checks.
- The first test is a **happy path**: a fully valid object, the method runs without an exception. If the method returns a value — assert it, not just the absence of an error: `assert user.validate() is True`.
- Then cover **all possible failure variants**: a separate test function per field and per rule: wrong type (`email=123`), length boundaries (min/max: `"1234567"`, `"a" * 257`), missing required character (`@`, `.`), forbidden characters (`"John@"`), non-bool flags (`is_active=1`).
- The base object is always valid; exactly one field is "broken" per test — so it is clear which rule fired.
- Expectation — `with pytest.raises(ValueError): user.validate()`. The error message is usually not checked: what matters is that exactly `ValueError` is raised, not another type.
- Do not call internal `_validate_*` directly — all their branches are reached through the public method (`validate()`).
- No `@pytest.mark.parametrize` — an explicit function per variant (function name = documentation of the failure reason).
- Names: `test_<method>_wrong_<field>_<reason>` (e.g., `test_validate_wrong_email_type`, `test_validate_wrong_email_small_len`, `test_validate_wrong_first_name_symbols`).
- Optionally: if the entity also validates values through property setters (`user.email = ...`), they also raise `ValueError` — covered with separate tests in the same style when needed.

```python
# backend/tests/test_entity/user/test_validate.py (reference)
from apps.user.entity import User


def test_validate_true():
    user = User(
        email="example@email.com",
        password="my_password",
        first_name="John",
        last_name="Doe",
    )
    assert user.validate() is True


def test_validate_wrong_email_type():
    user = User(
        email=123,
        password="my_password",
        first_name="John",
        last_name="Doe",
    )
    with pytest.raises(ValueError):
        user.validate()


def test_validate_wrong_password_small_len():
    user = User(
        email="example@email.com",
        password="1234567",
        first_name="John",
        last_name="Doe",
    )
    with pytest.raises(ValueError):
        user.validate()
```

## Test data

- Real user with password in init_data: `username`/`email` (email is passed into the login request body), password `"testpassword"` (see validation).
- Registration creates a user with the default role; admin is created in `init_data` with the admin role.
- Password in fixtures — no shorter than 8 characters (min. length per `/auth/register/` validation), e.g. `"testpassword"` or `"password123"`. Short passwords (< 8) return 422 — the fixture will not be created.

## Mocking external calls

- **External services** (real parsing/fetching of third-party platforms) — NOT executed: mock `httpx.AsyncClient` / the relevant client adapter.
- **LLM/embedding providers** — mock the provider/client.
- **Redis** — via the fakeredis autouse fixture `mock_redis`.
- ARQ tasks in tests are run directly as async functions (NOT via a worker).

## Phases (TDD)

- **RED** — you write the test, run it, it fails (no implementation) — that is exactly your goal.
- **GREEN** — implemented by the `backend` agent.
- **REFACTOR** — clean up the code; tests must stay green.

## Rules

- Tests are **isolated**: each test rolls back the transaction or creates its own data via fixtures; `init_data` is deployed per-test.
- String validation: empty strings → 422/400 (schema validation), check both valid and invalid values.
- Client is chosen by endpoint permissions: admin-only → `client_admin`, any authorized → `client_default`, public → `client_anonym`.
- Check **endpoint protection**: anonymous → 401; regular user on an admin endpoint → 403/404.
- Check the response: status, content (`detail`, `results`), response keys (no extra fields), `total_objects_count`.
- One test — one thing being checked; parametrize instead of duplicating.
- Test names: `test_<what>_<condition>_<expectation>` (usecase), `test_<endpoint>_<client>_<code>` (API `test_status`), `test_<method>_wrong_<field>_<reason>` (entity), with a docstring description in English.
- Don't write brittle tests (timeouts, real parsing, network dependency).

## Limitations

- Do not duplicate fixtures/helpers in files — use `conftest.py`.
- Don't run the entire pytest if there are more than 200 tests — only the affected areas.
- Comments and docstrings must be in English.

## Running tests

- The full command and config are in `.opencode/docs/project-spec/architecture-backend.md` (run commands).
- Domain entity tests follow the generic patterns above; seeds are added to `init_data` per the product spec.