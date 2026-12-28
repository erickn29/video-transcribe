---
name: typescript-frontend-nuxt-create-view
description: Creating a page/component in Nuxt 4 (Vue 3, SSR) for the project frontend in TypeScript. Use when creating or editing pages in `frontend/app/pages/` or components in `frontend/app/components/` — Nuxt UI forms, tables, loading/empty/error states, error handling.
---

# Creating a page/component (Nuxt 4, SSR)

## Context

- Frontend is Vue 3 + Nuxt 4 (SSR), **TypeScript** (strict). Sources live in `app/`.
- UI library Nuxt UI v3 (`UButton`, `UInput`, `UCard`, `UAvatar`, `UBadge`, `USkeleton`,
  `USeparator`, `UDropdownMenu`, `UToaster`) — components are auto-registered by the `@nuxt/ui` module;
  styles — Tailwind CSS 4 (дизайн-токены `--ui-*`, иконки `i-lucide-*`).
- Paths: pages — `app/pages/...`, components — `app/components/...`, layouts — `app/layouts/`.
- Nuxt auto-imports `components/`, `composables/`, `utils/`. Nested `components/` folders add a
  prefix to the name (`components/items/ItemCard.vue` → `<ItemsItemCard>`);
  to use a short name — an explicit `import` or a group folder `components/(items)/`.

## Principles

- Composition API + `<script setup lang="ts">` (no Options API).
- Props/emits are typed (`defineProps<{ item: Item }>()`, `defineEmits<{ ... }>()`).
- All state lives in Pinia stores, the component reads it via `storeToRefs()`.
- Components receive data from `api.ts` through stores; on pages — loading happens on the client (after hydration).
- Don't use `any` — describe API response types (snake_case) in `shared/types/` and import them (`#shared/types/...`).
- Docstrings/comments must be in English.

## Component example

```vue
<!-- app/components/items/ItemCard.vue -->
<script setup lang="ts">
import type { Item } from '#shared/types/item'

defineProps<{ item: Item }>()
const emit = defineEmits<{ open: [id: string] }>()
</script>

<template>
  <UCard class="cursor-pointer" @click="emit('open', item.id)">
    <template #header>
      <div class="flex items-start justify-between gap-2">
        <span>{{ item.name }}</span>
        <UBadge v-if="!item.is_active" color="neutral" label="Inactive" />
      </div>
    </template>
    <!-- контент UCard — это дефолтный слот (слота #content в Nuxt UI v3 нет) -->
    <p class="line-clamp-3 text-sm text-muted-color">{{ item.description }}</p>
  </UCard>
</template>
```

## Page with data loading (store + states)

```vue
<!-- app/pages/items/index.vue -->
<script setup lang="ts">
import { onMounted } from 'vue'
import ItemCard from '~/components/items/ItemCard.vue'

definePageMeta({ middleware: 'auth', title: 'Items' })

const store = useItemsStore()
const { list: items, loading } = storeToRefs(store)

// SSR model: load authorized data on the client after hydration
// (see architecture-frontend.md) — the axios interceptor does not work on the server.
onMounted(async () => {
  try {
    await store.fetchItems()
  } catch {
    // the message is already saved in store.error; show a Toast — see «Error handling»
  }
})
</script>

<template>
  <div class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
    <template v-if="loading">
      <USkeleton v-for="i in 6" :key="i" class="h-40" />
    </template>

    <template v-else-if="items.length">
      <ItemCard
        v-for="item in items"
        :key="item.id"
        :item="item"
        @open="navigateTo(`/items/${item.id}`)"
      />
    </template>
  </div>

  <div v-if="!loading && items.length === 0" class="py-10 text-center text-muted-color">
    No items for the selected filters
  </div>
</template>
```

## States

| State | Implementation |
|---|---|
| loading | `USkeleton` (высота через классы `h-*`) |
| empty | empty state ("No data" / "No items for the selected filters") |
| error | `useToast()` + `toast.add({ color: 'error', ... })` (`<UToaster />` уже в `layouts/default.vue`) |
| success | the content itself |

## Error handling

```ts
const toast = useToast()

try {
  await store.fetchItems()
} catch (error) {
  toast.add({
    color: 'error',
    title: 'Loading error',
    description: (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      || 'Failed to load the list',
  })
}
```

## Pages, middleware and navigation

- Pages are files in `app/pages/` (Nuxt generates routes and lazy-loading itself). The `auth`/`guest`/`admin` role —
  via `definePageMeta({ middleware: 'auth' })` + files in `app/middleware/`. Admin routes — with an `is_admin` check.
- Navigation — `navigateTo()`; current query params — `useRoute()` / `useRouter()`.

## UI patterns

- Tabular lists — `UTable` + lazy pagination (pattern in `typescript-frontend-nuxt-create-pinia-store`).
- Forms — Nuxt UI (`UInput`, `USelect`/`USelectMenu`, `UCheckbox`, `UTextarea`, `UButton`); client-side validation is mandatory.
- Catalog — card grid with filters; the detail page — blocks from the architecture doc (`architecture-frontend.md`)
  and the product spec.

## Verification and context economy

- After each edit — the quick gate `npm run typecheck`; the heavy `npm run build` — once at the end, output to a file.
- Don't output the full HTML/SSR response of a page to context: write it to a temp file and check specific markers (grep/read a fragment).
- Don't dig into `node_modules` to "see how a library works" without a clear need — search pointwise
  (grep the needed package) or check the documentation.
