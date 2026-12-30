import { screen, waitFor } from "@testing-library/react"
import type { UserEvent } from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { describe, expect, it } from "vitest"

import { getToken } from "@/auth/token"
import { makeToken, renderApp } from "../helpers"
import { API, server } from "../server"

const VALUES = {
  username: "bob",
  name: "Bob",
  surname: "Brown",
  phone: "+972501234567",
  email: "bob@example.com",
  password: "Secret_1",
  confirmPassword: "Secret_1",
}

type Values = typeof VALUES

function input(id: keyof Values): HTMLInputElement {
  return document.getElementById(id) as HTMLInputElement
}

async function fill(user: UserEvent, values: Partial<Values> = {}) {
  for (const [id, value] of Object.entries({ ...VALUES, ...values })) {
    if (value) {
      await user.type(input(id as keyof Values), value)
    }
  }
}

const submitButton = () => screen.getByRole("button", { name: "Create Account" })

describe("button", () => {
  it("is available when every field is correct", async () => {
    const user = renderApp("/register")
    expect(submitButton()).toBeDisabled()
    expect(screen.getAllByText("*")).toHaveLength(7)

    await fill(user)
    expect(submitButton()).toBeEnabled()
    expect(screen.queryByText("*")).not.toBeInTheDocument()
  })

  it.each<Partial<Values>>([
    { username: "" },
    { phone: "+9725" },
    { password: "secret_1", confirmPassword: "secret_1" },
    { confirmPassword: "Secret_2" },
  ])("is blocked: %j", async (values) => {
    const user = renderApp("/register")
    await fill(user, values)

    expect(submitButton()).toBeDisabled()
  })
})

describe("password", () => {
  it.each([
    ["Aa1_", "At least 8 characters"],
    ["secret_1", "At least 1 capital letter"],
    ["SECRET_1", "At least 1 small letter"],
    ["Secret__", "At least 1 digit"],
    ["Secret11", "At least 1 of ! @ _"],
  ])("%s breaks only the rule: %s", async (password, brokenRule) => {
    const user = renderApp("/register")
    await user.type(input("password"), password)

    const broken = screen.getAllByRole("listitem").filter((item) => !item.querySelector("svg"))
    expect(broken.map((item) => item.textContent)).toEqual([brokenRule])
  })

  it("is shown and hidden separately in each field", async () => {
    const user = renderApp("/register")
    await user.click(screen.getAllByRole("button", { name: "Show password" })[0])

    expect(input("password").type).toBe("text")
    expect(input("confirmPassword").type).toBe("password")

    await user.click(screen.getByRole("button", { name: "Hide password" }))
    expect(input("password").type).toBe("password")
  })

  it("cannot be pasted into the confirmation", async () => {
    const user = renderApp("/register")
    await user.click(input("confirmPassword"))
    await user.paste("Secret_1")
    expect(input("confirmPassword")).toHaveValue("")

    await user.click(input("password"))
    await user.paste("Secret_1")
    expect(input("password")).toHaveValue("Secret_1")
  })
})

describe("submit", () => {
  it("registers, logs in and opens the main page", async () => {
    const token = makeToken({ username: "bob" })
    const bodies: unknown[] = []
    server.use(
      http.post(`${API}/auth/register`, async ({ request }) => {
        bodies.push(await request.json())
        return new HttpResponse(null, { status: 201 })
      }),
      http.post(`${API}/auth/login`, async ({ request }) => {
        bodies.push(await request.json())
        return HttpResponse.json({ token, token_type: "bearer" })
      }),
    )
    const user = renderApp("/register")
    await fill(user)
    await user.click(submitButton())

    await waitFor(() => expect(window.location.pathname).toBe("/main"))
    expect(getToken()).toBe(token)
    const { username, name, surname, phone, email, password } = VALUES
    expect(bodies).toEqual([
      { username, name, surname, phone, email, password },
      { username, password },
    ])
  })

  it.each<[Partial<Values>, string]>([
    [{ username: "b" }, "From 2 to 50 characters"],
    [{ phone: "0501234567" }, "Optional +, then 8 to 15 digits, not starting with 0"],
    [{ email: "very.long.address@example-site.com" }, "At most 30 characters"],
    [{ email: "bob@example" }, "Invalid email address"],
  ])("sends nothing and shows the field error: %j", async (values, text) => {
    // a request would fail the test: there is no prepared answer
    const user = renderApp("/register")
    await fill(user, values)
    await user.click(submitButton())
    expect(screen.getByRole("alert")).toHaveTextContent(text)

    // the error disappears when the field is changed
    await user.type(input(Object.keys(values)[0] as keyof Values), "1")
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })

  it.each([
    ["409", () => HttpResponse.json({ detail: "x" }, { status: 409 }), "User already exists"],
    ["422", () => HttpResponse.json({ detail: [{ msg: "a" }, { msg: "b" }] }, { status: 422 }), "a; b"],
    ["429", () => HttpResponse.json({ detail: "You are still blocked" }, { status: 429 }), "You are still blocked"],
    ["500", () => HttpResponse.json({}, { status: 500 }), "Registration failed"],
    ["no server", () => HttpResponse.error(), "Server is unavailable, try again later"],
  ])("shows the error: %s", async (_name, answer, text) => {
    server.use(http.post(`${API}/auth/register`, answer))
    const user = renderApp("/register")
    await fill(user)
    await user.click(submitButton())

    expect(await screen.findByRole("alert")).toHaveTextContent(text)
    expect(window.location.pathname).toBe("/register")
    expect(getToken()).toBeNull()
  })
})
