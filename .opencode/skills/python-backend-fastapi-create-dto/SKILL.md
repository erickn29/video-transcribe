---
name: python-backend-fastapi-create-dto
description: Creating Pydantic v2 schemas (DTO) for a backend entity in the project backend. Use when writing or editing `dto.py` in `apps/<entity>/` — Input/Update/Output/List schemas, ConfigDict(from_attributes=True), PaginatorSchema inheritance, filter schemas.
---

# Creating DTOs (dto.py)

## Context

The file `apps/<entity>/dto.py` is required in clean architecture. Pydantic v2 schemas for input, update, output, and list live here.
The set of fields comes from `.opencode/docs/product-spec/main.md`; the example below uses a neutral entity `Item`.

## Example

```python
# apps/item/dto.py
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from utils.paginator import PaginatorSchema


class ItemOutputSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    category_id: UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ItemUpdateSchema(BaseModel):
    name: str | None = None
    description: str | None = None
    category_id: UUID | None = None
    is_active: bool | None = None


class ItemFilterSchema(BaseModel):
    category_id: UUID | None = None
    q: str | None = None  # search by name/description


class ItemListOutputSchema(PaginatorSchema):
    results: list[ItemOutputSchema]
```

## Rules

- Output schemas: `model_config = ConfigDict(from_attributes=True)`.
- List responses inherit `PaginatorSchema` (`utils/paginator.py`) and override `results`.
- Extract filters into a separate `*FilterSchema`.
- Input/Update schemas — plain `BaseModel`, without `from_attributes`.
- Pydantic v2 (not v1): `model_dump()` instead of `.dict()`, `model_validate()` instead of `.parse_obj()`.
- Validate fields via `Field(...)` (max_length, min_length, ranges as defined in the product spec).
- Docstrings and comments must be in English.

> The entity in the example is a neutral `Item`. For other entities the pattern is the same:
> take the set of fields and filters from the product spec / task plan, not from this example.
