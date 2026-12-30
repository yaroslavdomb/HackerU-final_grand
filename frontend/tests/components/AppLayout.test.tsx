import { screen, within } from "@testing-library/react"
import { http, HttpResponse } from "msw"
import { expect, it } from "vitest"

import { getToken } from "@/auth/token"
import { logIn, renderApp } from "../helpers"
import { API, server } from "../server"

const pageButton = (name: string) =>
  within(screen.getByRole("navigation", { name: "Pages" })).getByRole("button", { name })

it("opens the pages and marks the active one", async () => {
  server.use(
    http.get(`${API}/tasks/`, () => HttpResponse.json({ tasks: [], page_info: { has_more: false } })),
  )
  logIn()
  const user = renderApp("/main")
  expect(pageButton("Main")).toHaveAttribute("aria-current", "page")

  for (const [name, path] of [
    ["Tasks", "/tasks"],
    ["Admin", "/admin"],
    ["Main", "/main"],
  ]) {
    await user.click(pageButton(name))
    expect(window.location.pathname).toBe(path)
    expect(pageButton(name)).toHaveAttribute("aria-current", "page")
    expect(document.querySelectorAll("header [aria-current]")).toHaveLength(1)
  }
})

it("shows who is logged in", () => {
  logIn("bob", "Senior")
  renderApp("/main")

  expect(screen.getByText("bob (Senior)")).toBeInTheDocument()
})

it("Log off removes the token and opens the login page", async () => {
  logIn()
  const user = renderApp("/main")
  await user.click(screen.getByRole("button", { name: "Log off" }))

  expect(getToken()).toBeNull()
  expect(window.location.pathname).toBe("/login")
})
