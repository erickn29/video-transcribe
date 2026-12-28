---
name: python-backend-fastapi-create-router
description: Creating a FastAPI router for a backend entity in the project backend. Use when writing or editing router in `api/v1/<entity>_router.py` — APIRouter, Depends(is_authenticated)/is_admin, response_model, error mapping.
---

# Creating a FastAPI router

## Context

Routers live flat in `backend/src/api/v1/<entity>_router.py` (without `apps/`!) and are registered in `api/v1/router_v1.py`. The example uses a neutral entity `Item`.

## Example

```python
# api/v1/item_router.py
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from apps.item.dto import (
    ItemFilterSchema, ItemListOutputSchema,
    ItemOutputSchema, ItemUpdateSchema,
)
from apps.item.usecase import (
    FilterItemUseCase, GetItemByIdUseCase, UpdateItemUseCase,
)
from deps.auth import is_admin, is_authenticated
from schema.user import UserOutputSchema

router = APIRouter()


@router.get(
    "/{item_id}/",
    response_model=ItemOutputSchema,
)
async def get_item_by_id(
    item_id: UUID,
    user: Annotated[UserOutputSchema, Depends(is_authenticated)],
) -> ItemOutputSchema:
    """Get the item card."""
    try:
        return await GetItemByIdUseCase().execute(item_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post(
    "/filter/",
    response_model=ItemListOutputSchema,
)
async def filter_items(
    filters: ItemFilterSchema,
    user: Annotated[UserOutputSchema, Depends(is_authenticated)],
    page: int = 1,
    limit: int = 10,
) -> ItemListOutputSchema:
    """List items with filters and pagination."""
    if page < 1 or limit < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Page and limit must be greater than zero",
        )
    return await FilterItemUseCase().execute(filters, page=page, limit=limit)


@router.patch(
    "/{item_id}/",
    response_model=ItemOutputSchema,
)
async def update_item(
    item_id: UUID,
    data: ItemUpdateSchema,
    user: Annotated[UserOutputSchema, Depends(is_admin)],
) -> ItemOutputSchema:
    """Admin correction of an item."""
    try:
        return await UpdateItemUseCase().execute(item_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
```

```python
# api/v1/router_v1.py (fragment — registration)
from api.v1.item_router import router as item_router

router.include_router(item_router, prefix="/items", tags=["Items"])
```

## Rules

- Router is transport only: reads parameters, calls the usecase, maps errors to HTTP.
- The response model is set in `response_model`; values are not lost (no "extra" fields returned).
- `@router.post("/filter/")` — list pattern: query params `page`, `limit`; body — `*FilterSchema`.
- Auth via `Annotated[UserOutputSchema, Depends(is_authenticated)]` / `Depends(is_admin)` from `deps/auth.py`. The current user type is `UserOutputSchema` (Pydantic schema from `schema/`); dependencies read `request.user` (auth/user schemas are described in `architecture-backend.md`).
- Base roles are `user` (default) and `admin` (`is_admin`); product-specific roles and permissions — per `.opencode/docs/product-spec/main.md`. Dependencies from `deps/auth.py`.
- Map business-logic errors (`ValueError`) to `HTTPException` with a clear `detail`.
- Docstrings (English) on endpoints — mandatory.
- Idempotency: manual write endpoints should be idempotent where possible; heavy operations — via ARQ tasks, the endpoint only enqueues the task.

## Agent usage schema

| Folder/file | Action |
|---|---|
| `models/` + `models/__init__.py` | add the model (or `apps/<entity>` + registration) |
| `apps/<entity>/dto.py` | add DTO schemas |
| `apps/<entity>/repository.py` | add the repository |
| `apps/<entity>/usecase.py` | add usecase classes |
| `api/v1/<entity>_router.py` | new router |
| `api/v1/router_v1.py` | register the router with a `prefix` |
