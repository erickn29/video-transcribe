---
name: typescript-frontend-playwright-write-test
description: Writing Playwright e2e tests for the project frontend (Nuxt 4, SSR, TypeScript). Use when writing tests in `frontend/e2e/` — config, spec files, page objects, backend API mocking (page.route), web-first assertions. Tests are independent of the backend. Code only, no browser verification.
---

# Writing Playwright e2e tests

## Context

- Frontend — Vue 3 + Nuxt 4 (SSR), **TypeScript** (strict). Sources live in `frontend/app/`.
- Dev: `npm run dev` (Nuxt, port `:3000`). In `nuxt.config.ts` `/api` is proxied to the backend
  (`nitro.devProxy`), but for e2e **the backend is NOT used**: every `/api/v1/**` request is mocked
  with `page.route()`. Tests are fully independent of the backend — no DB, no `:8000`, no external calls.
- Playwright Test runner (TypeScript, `@playwright/test`). Tests in `frontend/e2e/`.
- UI library Nuxt UI v3 (`UButton`, `UInput`, `UAvatar`, `UDropdownMenu`, `UToaster`, ...) —
  components are auto-registered by the `@nuxt/ui` module. Auth — cookies
  `access_token` / `refresh_token` (axios refresh+queue interceptor in `app/utils/api.ts`).
- Pages and their behavior — in `.opencode/docs/product-spec/main.md` (as needed) and
  `.opencode/docs/project-spec/architecture-frontend.md`. API contract and response shapes
  (fields, snake_case) — in `architecture-backend.md` and `frontend/shared/types/`.

## Principle: the backend is mocked

Tests interact only with the frontend (Nuxt on `:3000`). All `/api/v1/**` calls are intercepted by
`page.route()` and answered with fixture data that matches the API contract. Consequences:

- No backend running, no real DB, no real users — a test must pass with only the frontend up.
- Each test controls exactly what the API returns (data, status codes, errors) — that is how we
  test states: empty, loading, validation error, 403/404, etc.
- **Do not write a test that requires a real backend.** If a scenario needs an endpoint response —
  mock it with a fixture.
- **SSR caveat:** `page.route()` intercepts only **browser** requests. In this app all API calls
  happen client-side (axios in stores/composables, `baseURL: '/api/v1'`), so this works today.
  If a future change adds SSR data fetching (`useFetch`/`$fetch`/`useAsyncData`), those requests
  run inside the Nuxt server and bypass `page.route()` — such scenarios must be re-evaluated
  (e.g. mock server-side or avoid SSR fetching in the tested flow).

## What to test

- **E2E scenarios** from the product spec: auth flows (register/login/logout, session
  persistence, redirects), domain pages (lists, filters, pagination, detail, create/edit/delete).
- **RBAC / access** via UI: anonymous on a protected route → redirect to `/login`; a regular
  `user` cannot reach admin pages/actions; requesting someone else's/unavailable resource → 403/404
  (mock the response with the corresponding status).
- **Edge cases**: empty states («No data»), loading, validation errors (required fields, formats),
  pagination boundaries (first/last/empty page).
- Test **user-visible behavior**: what the user sees and interacts with — not implementation
  details (CSS classes, function names, internal state).

## Where to place

```
frontend/
├── e2e/
│   ├── *.spec.ts                 # test files (one file per feature/flow)
│   ├── pages/                    # Page Object Models (POM)
│   ├── api/                      # backend mocks
│   │   ├── mock.ts               # mockBackend(page, handlers) helper
│   │   └── fixtures/             # JSON/typed fixture builders per entity
│   ├── fixtures.ts               # custom test fixtures (if needed)
│   └── auth.setup.ts             # storageState authentication (setup project)
├── playwright.config.ts
├── .gitignore                    # playwright/.auth/, test-results/
└── package.json                  # script "test:e2e"
```

## Setup (when Playwright infrastructure is missing)

Do this once, when `frontend/playwright.config.ts` does not exist yet:

1. Install: `npm i -D @playwright/test` and install a browser:
   `npx playwright install chromium`.
2. Add script to `package.json`: `"test:e2e": "playwright test"`.
3. Create `frontend/playwright.config.ts`:

```ts
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: 'line',
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
      dependencies: ['setup'],
    },
  ],
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:3000',
    reuseExistingServer: true,
    timeout: 120000,
  },
})
```

4. Add to `frontend/.gitignore`: `playwright/.auth/`, `test-results/`.
5. `frontend/e2e/auth.setup.ts` — authenticate once with mocked API, save storageState
   (see «Authentication»).

> No backend is started: `webServer` runs only `npm run dev` for the frontend. All API calls
> are answered by the mocks in `e2e/api/`.

## Mocking the backend API

Central helper `e2e/api/mock.ts` — install route handlers for `/api/v1/**`:

```ts
// frontend/e2e/api/mock.ts
import { type Page, type Route } from '@playwright/test'

export type Handler = (route: Route, params: URLSearchParams) => Promise<void> | void

export type MockConfig = {
  handlers: Record<string, Handler>   // e.g. 'GET /users/me/'
  fallback?: Handler                  // default: 404 for unmocked endpoints
}

// Per-page state: multiple mockBackend() calls MERGE into one shared route
const handlersPerPage = new WeakMap<Page, Map<string, Handler>>()
const fallbackPerPage = new WeakMap<Page, Handler>()
const installedPerPage = new WeakSet<Page>()

const routeKey = (route: Route): string => {
  const req = route.request()
  const url = new URL(req.url())
  return `${req.method()} ${url.pathname.replace(/^\/api\/v1/, '')}`
}

export async function mockBackend(page: Page, cfg: MockConfig): Promise<void> {
  let handlers = handlersPerPage.get(page)
  if (!handlers) {
    handlers = new Map()
    handlersPerPage.set(page, handlers)
  }
  for (const [key, handler] of Object.entries(cfg.handlers)) handlers.set(key, handler)
  if (cfg.fallback) fallbackPerPage.set(page, cfg.fallback)

  if (installedPerPage.has(page)) return // route already installed — just merged new handlers
  installedPerPage.add(page)

  await page.route('**/api/v1/**', async (route) => {
    const key = routeKey(route)
    const handler = handlers!.get(key)
    if (handler) {
      await handler(route, new URL(route.request().url()).searchParams)
      return
    }
    const fallback = fallbackPerPage.get(page)
    if (fallback) {
      await fallback(route, new URL(route.request().url()).searchParams)
      return
    }
    await route.fulfill({ status: 404, json: { detail: 'Not mocked' } })
  })
}

// helpers to answer with JSON/errors
export const json = (body: unknown, status = 200) => (route: Route) =>
  route.fulfill({ status, json: body as object })

export const error = (status: number, detail: string) => (route: Route) =>
  route.fulfill({ status, json: { detail } })
```

Fixtures per entity (`e2e/api/fixtures/`) are **typed per the API contract** from
`frontend/shared/types/` (snake_case) and `architecture-backend.md` — the same shapes the real
backend returns. Example:

```ts
// frontend/e2e/api/fixtures/user.ts
import type { User } from '#shared/types/user'

export const adminUser = (): User => ({
  id: '00000000-0000-0000-0000-000000000001',
  email: 'admin@example.com',
  first_name: 'Admin',
  last_name: 'User',
  is_active: true,
  is_admin: true,
  is_verified: true,
  is_deleted: false,
  created_at: '2026-01-01T00:00:00+00:00',
  updated_at: '2026-01-01T00:00:00+00:00',
})
```

Common contract handlers used by many specs (auth, `users/me/`, refresh) — place them in
`e2e/api/contract.ts` and reuse instead of redefining per spec:

```ts
// frontend/e2e/api/contract.ts
import { type Page } from '@playwright/test'
import { mockBackend, json } from './mock'
import { adminUser, regularUser } from './fixtures/user'

export async function mockAuth(page: Page, asAdmin = false): Promise<void> {
  const user = asAdmin ? adminUser() : regularUser()
  await mockBackend(page, {
    handlers: {
      'POST /auth/login/': json({ access_token: 'access', refresh_token: 'refresh', user }),
      'POST /auth/register/': json({ access_token: 'access', refresh_token: 'refresh', user }),
      'GET /auth/token/refresh/': json({ access_token: 'access', refresh_token: 'refresh' }),
      'GET /users/me/': json(user),
    },
  })
}
```

In a spec, install mocks in `beforeEach` **before** navigating. Multiple `mockBackend` calls
merge into a single route handler, so `mockAuth` + feature handlers can be combined freely:

```ts
test.beforeEach(async ({ page }) => {
  await mockAuth(page)
  await mockBackend(page, {
    handlers: { 'GET /items/': json(listFixture()) },
  })
})
```

Rules for mocks:
- Mock **only what the scenario needs**; everything unmocked returns 404 (and the test fails
  loudly if the app calls something unexpected).
- Match on `METHOD path` — the exact contract; a request the app makes with a different method
  is a real bug, not a mock miss.
- For lists use the `PaginatorSchema` shape (`results`, `total_objects_count`, ...) per the DTO.
- To test error/edge states, return the status the real backend would return: `error(400, ...)`,
  `error(403, ...)`, `error(404, ...)`, empty `results`, `{}` for `users/me/` with 401, etc.

## Authentication

The app authenticates with `access_token` / `refresh_token` cookies. Log in once in a
**setup project** with the mocked auth API and reuse the state, so most tests start already
authenticated:

```ts
// frontend/e2e/auth.setup.ts
import { test as setup } from '@playwright/test'
import path from 'path'
import { mockAuth } from './api/contract'

const adminFile = path.join(__dirname, '../playwright/.auth/admin.json')
const userFile = path.join(__dirname, '../playwright/.auth/user.json')

setup('authenticate as admin', async ({ page }) => {
  await mockAuth(page, true)
  await page.goto('/login')
  await page.getByLabel('Email').fill('admin@example.com')
  await page.getByLabel('Password').fill('testpassword')
  await page.getByRole('button', { name: 'Login' }).click()
  await page.waitForURL('**/')
  await page.context().storageState({ path: adminFile })
})

setup('authenticate as user', async ({ page }) => {
  await mockAuth(page, false)
  await page.goto('/login')
  await page.getByLabel('Email').fill('user@example.com')
  await page.getByLabel('Password').fill('testpassword')
  await page.getByRole('button', { name: 'Login' }).click()
  await page.waitForURL('**/')
  await page.context().storageState({ path: userFile })
})
```

Apply different roles per file/group with `test.use`:

```ts
test.use({ storageState: 'playwright/.auth/admin.json' })
```

Note: tests that need a **specific API response** (e.g. an empty list, an error) install their own
`mockBackend` handlers **in the test** — `storageState` covers only auth, not data. `users/me/`
(profile) is usually still needed after login: reinstall `mockAuth` or at least
`GET /users/me/` in the spec that depends on the profile.

## Patterns

- Group tests with `test.describe`; per-test setup in `test.beforeEach` (e.g. `page.goto`).
- **Locators**: prefer user-facing attributes — `getByRole`, `getByLabel`, `getByPlaceholder`,
  `getByText`, `getByTestId` (only if the app exposes stable `data-testid`). Chain/filter
  (`page.getByRole('listitem').filter({ hasText: '...' })`) to narrow scope.
  Avoid XPath and brittle CSS-class selectors.
- **UToaster/notifications:** `UToaster` renders a screen-reader live region
  (`<span role="alert">`) in addition to the visible toast, so `getByText('...')` may match 2
  elements (strict-mode violation). Use `{ exact: true }` — `getByText('Invalid credentials', { exact: true })`
  resolves to the visible toast title/description only.
- **Web-first assertions** — they auto-wait and retry:
  ```ts
  await expect(page.getByText('Welcome')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Installation' })).toBeVisible()
  ```
  Do NOT use manual synchronous assertions (`expect(await page.foo().isVisible()).toBe(true)`).
- **No arbitrary sleeps** (`page.waitForTimeout`). Rely on auto-waiting of actions and
  web-first assertions.
- **Page Object Models** (`e2e/pages/`) — encapsulate locators and actions per page;
  tests describe scenarios, POM describes how.

```ts
// frontend/e2e/pages/LoginPage.ts
import { type Page } from '@playwright/test'

export class LoginPage {
  constructor(private readonly page: Page) {}

  async login(email: string, password: string): Promise<void> {
    await this.page.getByLabel('Email').fill(email)
    await this.page.getByLabel('Password').fill(password)
    await this.page.getByRole('button', { name: 'Login' }).click()
  }
}
```

- **Isolation**: every test runs in a fresh browser context (Playwright default). Do not rely
  on data left by another test.
- **Backend is mocked** with `page.route()` (see «Mocking the backend API»); install handlers in
  `beforeEach` before navigating.

## Example spec

```ts
// frontend/e2e/login.spec.ts
import { test, expect } from '@playwright/test'
import { mockAuth } from './api/contract'

test.beforeEach(async ({ page }) => {
  await mockAuth(page)
})

test.describe('Login', () => {
  test('valid credentials sign the user in', async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel('Email').fill('user@example.com')
    await page.getByLabel('Password').fill('testpassword')
    await page.getByRole('button', { name: 'Login' }).click()
    await expect(page).toHaveURL('**/')
    await expect(page.getByRole('heading', { name: 'Home' })).toBeVisible()
  })

  test('invalid credentials show an error', async ({ page }) => {
    // mock the login failure — the backend would return 400 with this detail
    await mockBackend(page, { handlers: { 'POST /auth/login/': error(400, 'Invalid credentials') } })
    await page.goto('/login')
    await page.getByLabel('Email').fill('user@example.com')
    await page.getByLabel('Password').fill('wrong-password')
    await page.getByRole('button', { name: 'Login' }).click()
    await expect(page.getByText(/invalid|error/i)).toBeVisible()
  })
})
```

## RBAC / access examples

`test.use` must be called at the top level of the file or inside `test.describe` — never inside a
test body.

```ts
test('anonymous is redirected to login on a protected route', async ({ page }) => {
  // auth middleware checks the cookie; no access_token cookie → /login (no API needed)
  await page.goto('/profile')
  await expect(page).toHaveURL(/\/login/)
})

test.describe('regular user access', () => {
  test.use({ storageState: 'playwright/.auth/user.json' })

  test('cannot access admin pages', async ({ page }) => {
    await page.goto('/dashboard') // admin-only route
    await expect(page).not.toHaveURL(/\/dashboard/)
    // or expect an access-denied message/redirect
  })

  test('requesting a forbidden resource shows 403', async ({ page }) => {
    await mockBackend(page, { handlers: { 'GET /admin/stats/': error(403, 'Forbidden') } })
    await page.goto('/admin/stats')
    await expect(page.getByText(/forbidden/i)).toBeVisible()
  })
})
```

## Rules

- One test — one scenario being verified; use `test.describe` for grouping.
- Names describe the scenario (English), e.g. `valid credentials sign the user in`.
- Comments and docstrings — in English.
- **No dependency on the backend**: every `/api/v1/**` call the app makes is answered by a mock.
  A test must pass with only the frontend (Nuxt `:3000`) running.
- Do not test third-party services; mock them.
- Do not rely on fixed timing; use auto-waiting and web-first assertions.
- Tests are isolated; each test installs the mocks (and thereby the data) it needs.

## Verification and context economy

- After each edit — quick gate `npm run typecheck` (limit output with
  `Select-Object -Last`/`-First` if large).
- Run only the affected specs, headless:
  `npx playwright test e2e/login.spec.ts --reporter=line`.
  Output to a file / read only the tail, do not dump the full log into context.
- Do NOT use the browser MCP tools (`playwright_*`, `chrome-devtools_*`) — this is code
  writing + headless runs only.
- The backend is NOT needed: only the Nuxt frontend (`:3000`, started by `webServer`) must be up.
