---
name: python-backend-fastapi-create-usecase
description: Writing a usecase for a backend entity in the project backend. Use when writing or editing `usecase.py` in `apps/<entity>/` — UseCase class with execute(), DI, validation/limits/RBAC, error mapping.
---

# Writing a usecase (usecase.py)

## Context

The file `apps/<entity>/usecase.py` is required in clean architecture. Each business scenario is a separate class with an `execute()` method. Business logic lives in the usecase: validation, FK and permission checks, orchestration. The example uses a neutral entity `Item`.

## Example

```python
# apps/item/usecase.py
from uuid import UUID

from apps.item.dto import (
    ItemFilterSchema, ItemListOutputSchema,
    ItemOutputSchema, ItemUpdateSchema,
)
from apps.item.repository import ItemRepo
from utils.paginator import Paginator


class GetItemByIdUseCase:
    def __init__(self, item_repo: type[ItemRepo] = ItemRepo):
        self.item_repo = item_repo()

    async def execute(self, item_id: UUID) -> ItemOutputSchema:
        item = await self.item_repo.find(id=item_id)
        if not item:
            raise ValueError(f"Item {item_id} not found")
        return ItemOutputSchema.model_validate(item)


class UpdateItemUseCase:
    def __init__(self, item_repo: type[ItemRepo] = ItemRepo):
        self.item_repo = item_repo()

    async def execute(
        self, item_id: UUID, data: ItemUpdateSchema
    ) -> ItemOutputSchema:
        item = await self.item_repo.find(id=item_id)
        if not item:
            raise ValueError(f"Item {item_id} not found")
        return await self.item_repo.update(  # type: ignore
            instance=item,
            dto=ItemOutputSchema,
            **data.model_dump(exclude_none=True),
        )


class FilterItemUseCase:
    def __init__(self, item_repo: type[ItemRepo] = ItemRepo):
        self.item_repo = item_repo()
        self.paginator = Paginator(self.item_repo)

    async def execute(
        self, filters: ItemFilterSchema, page: int = 1, limit: int = 10
    ) -> ItemListOutputSchema:
        results = await self.paginator.get_results_by_query_v2(
            page=page,
            limit=limit,
            dto=ItemOutputSchema,
            query=self.item_repo.get_query(filters),
            count_query=self.item_repo.get_count_query(filters),
        )
        return ItemListOutputSchema(**results.model_dump())
```

## Rules

- Each usecase is a separate class with `execute()`.
- Repositories via DI in the constructor: `type[Repo] = Repo`.
- Order in `execute()`: validation and checks (FKs exist, permissions, soft delete) first, then create/update.
- Soft delete — `repo.update(instance=..., is_deleted=True)`, not `repo.delete`.
- Business-logic errors — `raise ValueError(...)`; wrap in `HTTPException(400)` in the router (see the `python-backend-fastapi-create-router` skill).
- Result validation — `ModelSchema.model_validate(obj)`.
- RBAC checks (role, access to the object) are done at the router level via `deps/auth.py` dependencies, but object ownership checks (IDOR) — in the usecase.
- Heavy/background work — ARQ tasks in `apps/<entity>/tasks.py`, NOT inside an HTTP usecase (see `architecture-backend.md`).
- Docstrings and comments must be in English.
