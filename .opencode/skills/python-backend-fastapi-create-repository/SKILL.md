---
name: python-backend-fastapi-create-repository
description: Creating a repository for a backend entity in the project backend. Use when writing or editing `repository.py` in `apps/<entity>/` — BaseRepo[Model] subclass, get_query/get_count_query for filtering and pagination.
---

# Creating a repository (repository.py)

## Context

The file `apps/<entity>/repository.py` is required in clean architecture. The repository inherits `BaseRepo[Model]` from `repositories/db/base.py` and adds queries for filtering/pagination. The example uses a neutral entity `Item`.

## Example

```python
# apps/item/repository.py
from sqlalchemy import Select, func, or_, select

from apps.item.dto import ItemFilterSchema
from models.item import Item
from repositories.db.base import BaseRepo
from utils.database import DatabaseHelper, db_conn


class ItemRepo(BaseRepo[Item]):
    model = Item

    def __init__(self, connection: DatabaseHelper = db_conn):
        self._db = connection
        super().__init__(connection)

    def get_query(self, filters: ItemFilterSchema) -> Select:
        filters_dict = filters.model_dump(exclude_none=True, exclude_unset=True)
        query = select(self.model).filter(self.model.is_deleted == False)
        if filters.q:
            query = query.filter(
                or_(
                    self.model.name.ilike(f"%{filters.q}%"),
                    self.model.description.ilike(f"%{filters.q}%"),
                )
            )
        for key in ("category_id",):
            value = filters_dict.get(key)
            if value is not None:
                query = query.filter(getattr(self.model, key) == value)
        return query

    def get_count_query(self, filters: ItemFilterSchema) -> Select:
        filters_dict = filters.model_dump(exclude_none=True, exclude_unset=True)
        query = select(func.count(self.model.id)).filter(self.model.is_deleted == False)
        if filters.q:
            query = query.filter(
                or_(
                    self.model.name.ilike(f"%{filters.q}%"),
                    self.model.description.ilike(f"%{filters.q}%"),
                )
            )
        for key in ("category_id",):
            value = filters_dict.get(key)
            if value is not None:
                query = query.filter(getattr(self.model, key) == value)
        return query
```

## Rules

- Inherit `BaseRepo[Model]` from `repositories/db/base.py`, set `model`.
- Base methods of `BaseRepo`: `find`, `get_or_none`, `get`, `create`, `update`, `update_by_id`, `exists`, `count`, `filter`, `all`, `get_or_create`, `update_or_create`, `delete`.
- For filtering with pagination add `get_query` + `get_count_query`.
- Filters — kwargs `{column: value}` or operator dicts `{column: {"ilike": val}}` via `FilterCondition` (`exact`, `not_exact`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `like`, `ilike`, `between`, `any`).
- Eager loading via `joined_load=`/`select_in_load=` kwargs (they are `is_deleted`-aware); pass `dto=` to validate the result into a pydantic schema.
- Filter strings via `ilike` (partial match), numbers/ranges — with operators (`>=` etc.).
- Multi-text-field search — via `or_` (`func.lower` if needed).
- Don't forget to filter by `is_deleted == False` in queries.
- DI via constructor: `connection: DatabaseHelper = db_conn` (module-level `db_conn` singleton).
- Docstrings and comments must be in English.

> For complex aggregations the repository can add separate methods with `select`/`func`
> (see `.opencode/docs/project-spec/architecture-backend.md` and the product spec).
