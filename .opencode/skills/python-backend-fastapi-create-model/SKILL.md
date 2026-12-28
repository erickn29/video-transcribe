---
name: python-backend-fastapi-create-model
description: Creating a SQLAlchemy 2.0 ORM model in the project backend. Use when creating or editing a database model in `models/` or a new entity in `apps/<entity>/` — includes column types, FK, relationships, and registration in `models/__init__.py`.
---

# Creating a SQLAlchemy model

## Context

The backend lives in `backend/`. Clean architecture: each domain entity is a separate folder in `apps/<entity>/`.
The set of entities and their fields is defined in `.opencode/docs/product-spec/main.md`.

```
backend/src/
├── api/v1/            # FastAPI routers: api/v1/<entity>_router.py
├── apps/<entity>/     # clean architecture
│   ├── dto.py         # Pydantic v2 schemas (required)
│   ├── repository.py  # BaseRepo[Model] (required)
│   └── usecase.py     # UseCase classes with execute() (required)
├── auth/              # JWT backend + middleware
├── core/              # config, constants
├── deps/              # is_authenticated, is_admin, ...
├── models/            # SQLAlchemy 2.0 ORM models (registration in models/__init__.py)
├── repositories/      # BaseRepo + FilterCondition (repositories/db/base.py)
└── utils/             # database, cache, arq, paginator
```

## Model style

SQLAlchemy 2.0: `Mapped`/`mapped_column`. Models inherit `Base` (DeclarativeBase) from `models/base.py`.
The example below uses a neutral entity `Item` (table `items`) — replace the fields with the ones from
the product specification.

```python
# backend/src/models/item.py
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as SQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Item(Base):
    __tablename__ = "items"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[UUID | None] = mapped_column(
        SQLUUID(as_uuid=True), ForeignKey("categories.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, server_default="true"
    )

    # relationships — string references, imports at the bottom of the file
    category = relationship("Category", back_populates="items")
```

> The fields above are an illustrative example. Take the **actual set of fields, types and table names**
> from `.opencode/docs/product-spec/main.md` (the "What to store" list) and the task plan — not from this example.

## Rules

- `Base` provides: `id` (UUID), `is_deleted`, `created_at`, `updated_at` (tz-aware with server defaults) — no need to add them manually.
- FK: `ForeignKey("table.column")` + `SQLUUID(as_uuid=True)`.
- snake_case for tables and columns, PascalCase for classes.
- Table names are **plural**, per the "What to store" list in the product spec. On mismatch, product docs take priority.
- All PKs are UUID.
- Vector columns (embeddings) — use pgvector `Vector` only if the product spec requires embeddings; dimension from the embedding model config.
- `relationship` — via string references, imports at the bottom of the file (avoids circular imports). Relationships loaded together with the object on read — `lazy="selectin"`.
- Register the model in `models/__init__.py` (required for alembic autogenerate).
- Docstrings and comments must be in English.
