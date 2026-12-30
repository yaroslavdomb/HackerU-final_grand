import { http, HttpResponse } from "msw"
import { afterEach, beforeEach, expect, it, vi } from "vitest"

import { login } from "@/api/auth"
import { apiClient } from "@/api/client"
import { getToken, setToken } from "@/auth/token"
import { API, server } from "../server"

const assign = vi.fn()
const originalLocation = window.location

beforeEach(() => {
  assign.mockClear()
  // jsdom cannot open another page, so only the call is checked
  vi.stubGlobal("location", { href: originalLocation.href, origin: originalLocation.origin, assign })
})

afterEach(() => {
  vi.stubGlobal("location", originalLocation)
})

it.each([
  ["token", "Bearer token"],
  [null, null],
])("sends the token %s as the header %s", async (token, expected) => {
  let header: string | null = "not sent"
  server.use(
    http.get(`${API}/ping`, ({ request }) => {
      header = request.headers.get("Authorization")
      return HttpResponse.json({})
    }),
  )
  if (token) {
    setToken(token)
  }
  await apiClient.get("/api/v1/ping")

  expect(header).toBe(expected)
})

it("forgets the token and opens the login page on 401", async () => {
  server.use(http.get(`${API}/ping`, () => HttpResponse.json({ detail: "Token expired" }, { status: 401 })))
  setToken("token")

  await expect(apiClient.get("/api/v1/ping")).rejects.toThrow()
  expect(getToken()).toBeNull()
  expect(assign).toHaveBeenCalledExactlyOnceWith("/login")
})

it("stays on the login page when the password is wrong", async () => {
  server.use(http.post(`${API}/auth/login`, () => HttpResponse.json({ detail: "Wrong" }, { status: 401 })))

  await expect(login("alice", "wrong")).rejects.toThrow()
  expect(assign).not.toHaveBeenCalled()
})

it("keeps the token on other errors", async () => {
  server.use(http.get(`${API}/ping`, () => HttpResponse.json({ detail: "Forbidden" }, { status: 403 })))
  setToken("token")

  await expect(apiClient.get("/api/v1/ping")).rejects.toThrow()
  expect(getToken()).toBe("token")
  expect(assign).not.toHaveBeenCalled()
})
