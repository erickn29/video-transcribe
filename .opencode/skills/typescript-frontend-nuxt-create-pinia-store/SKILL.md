---
name: typescript-frontend-nuxt-create-pinia-store
description: Creating a Pinia setup store in Nuxt 4 (Vue 3, SSR) for the project frontend in TypeScript. Use when creating or editing stores in `frontend/app/stores/` — defineStore setup form, storeToRefs, API integration, loading/error states.
---

# Creating a Pinia store

## Context

- Pinia is connected by the `@pinia/nuxt` module: setup stores are auto-imported from `app/stores/*.ts`
  (in components `useXStore()` can be called without an import).
- **TypeScript**: state is typed, fields are snake_case, as in backend responses.
- Path: `app/stores/*.ts`.
- Data comes from the API through the axios client (`~/utils/api`).
- API response types live in `shared/types/` (alias `#shared`).

## Principles

- Always the setup form: `export const useXStore = defineStore('x', () => { ... })`.
- Store is only for UI state and data, NOT business logic.
- In components — via `storeToRefs()` (preserves reactivity).
- Empty initial state — `null`/`[]`, on error — `error` + return.

## Types (in `shared/types/`)

```ts
// shared/types/pagination.ts — mirrors the backend PaginatorSchema
export interface Paginated<T> {
  results: T[]
  total_objects_count: number
}

// shared/types/item.ts — example; fields per the product spec DTO
export interface Item {
  id: string
  name: string
  description: string | null
  is_active: boolean
  // ... remaining snake_case fields from <Entity>OutputSchema
}

export interface ItemFilters {
  category_id: string | null
  q: string | null
}
```

## Example

```ts
// app/stores/items.ts
import { ref } from 'vue'
import { defineStore } from 'pinia'
import api from '~/utils/api'
import type { Item, ItemFilters } from '#shared/types/item'
import type { Paginated } from '#shared/types/pagination'

export const useItemsStore = defineStore('items', () => {
  const list = ref<Item[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const totalCount = ref(0)
  const page = ref(1)
  const limit = ref(12)
  const filters = ref<ItemFilters>({ category_id: null, q: null })
  const current = ref<Item | null>(null)

  async function fetchItems(params: Record<string, string | number> = {}) {
    loading.value = true
    error.value = null
    try {
      const { data } = await api.post<Paginated<Item>>('/items/filter/', { ...filters.value }, {
        params: { page: page.value, limit: limit.value, ...params },
      })
      list.value = data.results ?? []
      totalCount.value = data.total_objects_count ?? 0
      return data
    } catch (err) {
      error.value =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
        || 'Failed to load the list'
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchCurrent(id: string) {
    loading.value = true
    error.value = null
    try {
      const { data } = await api.get<Item>(`/items/${id}/`)
      current.value = data
      return data
    } catch (err) {
      error.value =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
        || 'Failed to load the card'
      throw err
    } finally {
      loading.value = false
    }
  }

  function reset() {
    list.value = []
    filters.value = { category_id: null, q: null }
    page.value = 1
    totalCount.value = 0
    current.value = null
  }

  return { list, loading, error, totalCount, page, limit, filters, current, fetchItems, fetchCurrent, reset }
})
```

## Rules

- Loader actions: first `loading = true`, reset `error`, `try/catch/finally` to clear loading.
- On error — `throw err` after saving the message (the page catches it and shows a Toast).
- Filter and field keys are **snake_case** (as in backend schemas): `filters` goes into the body
  of `POST /<entities>/filter/` without renaming.
- Sync catalog filters with the URL (query) in the component/page, not in the store.
- Pagination is lazy: switching a page/filter triggers `fetch` again.
- Don't store non-reactive/mutable data in the store that can be computed.
- Docstrings/comments must be in English.

## Typical structure

| Folder | Purpose |
|---|---|
| `app/stores/auth.ts` | profile, tokens, `isAdmin` |
| `app/stores/<entities>.ts` | domain catalog: list, filters, pagination, current card (per the product spec) |

## Verification and context economy

- After edits — the quick gate `npm run typecheck`; don't run `build`/dev-server on every step.
- Don't output API responses in full: analyze the needed fields/fragments; write large payloads to a temp file when debugging.
- Align store types with backend DTOs (`dto.py`/API schemas) — read the needed fragments, not the whole file.
