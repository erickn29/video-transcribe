---
name: typescript-frontend-nuxt-api-integration
description: Integration of the project frontend (Nuxt 4, SSR) with the backend API. Use when working with `frontend/app/utils/api.ts`, axios client, interceptor, cookies, route middleware, or deployment/caching — API contract, refresh+queue, SSR.
---

# Integration with the backend API

The Nuxt skeleton (`app/utils/api.ts`, `composables/useAuth.ts`, `middleware/*`) is implemented.
This skill captures the API integration patterns to follow when adding new screens; domain endpoints
come from `.opencode/docs/product-spec/main.md`.

## API contract

Base URL: `/api/v1` — `runtimeConfig.public.apiUrl` (`NUXT_PUBLIC_API_URL`, default `/api/v1`).
The token is sent as the **cookie `access_token`** (not a header!).

| Endpoint | Purpose |
|---|---|
| `POST /auth/register/` | registration → `{user, access_token, refresh_token}` |
| `POST /auth/login/` | `{email, password}` → `{user, access_token, refresh_token}` |
| `GET /auth/token/refresh/` | reads the `refresh_token` cookie, returns `{access_token, refresh_token}` |
| `GET /users/me/` | current profile (`UserOutputSchema`) |
| domain endpoints | list/detail/filter/create/update per the product spec |

Lists respond with `PaginatorSchema` (`results`, `total_objects_count`, ...). Errors are in `err.response?.data?.detail`.

> Field/filter names in requests and responses are **snake_case**, as in backend schemas (no renaming
> on the frontend): `total_objects_count`, etc.

## Interceptor (`app/utils/api.ts` — implemented once at the skeleton stage)

The refresh + queue pattern (don't duplicate this logic in new files — reuse `api.ts`). It works as follows
(client side, after hydration — cookies are sent by the browser):
1. A request fails with **401** (no retry, no `/auth/token/refresh/`)
2. If a refresh is already in progress — the request is added to `failedQueue`
3. Otherwise — a single `GET /auth/token/refresh/` (reads the `refresh_token` cookie)
4. On success: new `access_token` in the cookie, emit `token-refreshed`, replay the queue, retry the original request
5. On failure: clear cookies, redirect to `/login`

The `token-refreshed` event is listened to by `composables/useAuth.ts` — don't create duplicate logic.

## Cookie helpers and SSR

- Read/write cookies via the Nuxt `useCookie` (works both on the server and the client) in
  `composables/useAuth.ts` — don't duplicate it elsewhere.
- SSR: the `login`/`register` pages and middleware redirects are handled on the server; authorized
  data is loaded on the client (see `architecture-frontend.md` → SSR data model).

## Middleware

- Page permissions — `definePageMeta({ middleware: 'auth' | 'guest' | 'admin' })` in `app/pages/*.vue`.
- The guards themselves — files `app/middleware/auth.ts`, `guest.ts`, `admin.ts` (use `useCookie`):
  - `auth` — no `access_token` → `navigateTo('/login')`;
  - `guest` — with a token → `navigateTo('/profile')` (the skeleton home; replace with the first
    domain page of the product);
  - `admin` — admin-only routes are available only with `is_admin`.

## Roles

- `user` — registered user (base role, default).
- `admin` — additionally has access to admin-only routes.
- Product-specific roles and permissions — per `.opencode/docs/product-spec/main.md`.

## Deployment and caching (Nuxt SSR)

- Prod: `npm run build` → `.output/` (Nitro SSR server), run the node process behind an nginx reverse proxy.
- nginx.conf (`frontend/`): `location / { proxy_pass http://127.0.0.1:3000; }`,
  `location /api/ { proxy_pass <backend>; }`.
- Don't cache authorized HTML responses (`Cache-Control: no-store`); anonymous pages — pointwise
  via `routeRules`. Built assets are hashed and served by Nuxt/Nitro (`/_nuxt/*-<hash>`).
- The `router.onError`/`isChunkLoadError` mechanics from Vite-SPA don't exist in Nuxt — errors are handled by `app/error.vue`.

## Verification and context economy

- Don't output API responses in full to context: analyze the needed fields/statuses/`detail` of errors; write large
  payloads to a temp file and read fragments.
- Do SSR API-integration checks pointwise: save the HTML response and search for a marker (needed data/error)
  with grep, don't dump the whole page.
- After edits in `api.ts`/middleware — the quick gate `npm run typecheck`; `build` — once at the end.
