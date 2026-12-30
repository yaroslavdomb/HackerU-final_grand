import "@testing-library/jest-dom/vitest"
import { cleanup } from "@testing-library/react"
import { afterAll, afterEach, beforeAll, expect, vi } from "vitest"

import { server } from "./server"

// jsdom has no matchMedia, the shadcn sidebar needs it
vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))

// a request without a prepared answer is an error of the test
let unexpectedRequests = 0

beforeAll(() =>
  server.listen({
    onUnhandledFrame({ defaults }) {
      unexpectedRequests += 1
      defaults.error()
    },
  }),
)

afterEach(() => {
  cleanup()
  server.resetHandlers()
  localStorage.clear()
  vi.restoreAllMocks()

  const count = unexpectedRequests
  unexpectedRequests = 0
  expect(count, "requests without a prepared answer").toBe(0)
})

afterAll(() => server.close())
