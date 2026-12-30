import { screen } from "@testing-library/react"
import { expect, it } from "vitest"

import { setToken } from "@/auth/token"
import { logIn, makeToken, renderApp } from "./helpers"

it.each(["/main", "/tasks", "/admin", "/users/bob/profile", "/unknown"])("%s without a token -> /login", (path) => {
  renderApp(path)

  expect(window.location.pathname).toBe("/login")
  expect(screen.getByRole("button", { name: "Login" })).toBeInTheDocument()
})

it("an expired token -> /login", () => {
  setToken(makeToken({ expiresInSec: -1 }))
  renderApp("/main")

  expect(window.location.pathname).toBe("/login")
})

it.each(["/", "/unknown"])("%s with a token -> /main", (path) => {
  logIn()
  renderApp(path)

  expect(window.location.pathname).toBe("/main")
  expect(screen.getByRole("heading", { name: "Welcome to Enterprise TaskFlow!" })).toBeInTheDocument()
})

it("registration is available without a token", () => {
  renderApp("/register")

  expect(screen.getByRole("button", { name: "Create Account" })).toBeInTheDocument()
})
