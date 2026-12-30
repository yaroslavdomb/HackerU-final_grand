import { screen, waitFor } from "@testing-library/react"
import { http, HttpResponse } from "msw"
import { expect, it } from "vitest"

import { getToken } from "@/auth/token"
import { makeToken, renderApp } from "../helpers"
import { API, server } from "../server"

async function submitLogin() {
  const user = renderApp("/login")
  await user.type(screen.getByLabelText(/Username/), "alice")
  await user.type(screen.getByLabelText(/Password/), "Secret_1")
  await user.click(screen.getByRole("button", { name: "Login" }))
}

it("saves the token and opens the main page", async () => {
  const token = makeToken()
  let body: unknown
  server.use(
    http.post(`${API}/auth/login`, async ({ request }) => {
      body = await request.json()
      return HttpResponse.json({ token, token_type: "bearer" })
    }),
  )
  await submitLogin()

  await waitFor(() => expect(window.location.pathname).toBe("/main"))
  expect(getToken()).toBe(token)
  expect(body).toEqual({ username: "alice", password: "Secret_1" })
})

it.each([
  ["401", () => HttpResponse.json({ detail: "x" }, { status: 401 }), "Invalid username or password"],
  ["422", () => HttpResponse.json({ detail: [{ msg: "a" }, { msg: "b" }] }, { status: 422 }), "a; b"],
  ["429", () => HttpResponse.json({ detail: "You are still blocked" }, { status: 429 }), "You are still blocked"],
  ["429 without a text", () => HttpResponse.json({}, { status: 429 }), "Too many attempts, try again later"],
  ["500", () => HttpResponse.json({}, { status: 500 }), "Login failed"],
  ["no server", () => HttpResponse.error(), "Server is unavailable, try again later"],
])("shows the error: %s", async (_name, answer, text) => {
  server.use(http.post(`${API}/auth/login`, answer))
  await submitLogin()

  expect(await screen.findByRole("alert")).toHaveTextContent(text)
  expect(window.location.pathname).toBe("/login")
  expect(getToken()).toBeNull()
  expect(screen.getByRole("button", { name: "Login" })).toBeEnabled()
})

it("marks an empty field with * and removes it when the field is filled", async () => {
  const user = renderApp("/login")
  expect(screen.getAllByText("*")).toHaveLength(2)

  await user.type(screen.getByLabelText(/Username/), "a")
  expect(screen.getAllByText("*")).toHaveLength(1)
})
