import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import { delay, http, HttpResponse } from "msw"
import { beforeEach, describe, expect, it } from "vitest"

import type { DiagnosticFull } from "@/api/admin"
import { USERS, logIn, renderApp, tableRows } from "../helpers"
import { API, server } from "../server"

const SHORT = {
  id: "abc",
  category: "All",
  executed_at: "2026-12-20T15:30:05Z",
  duration_sec: 8.1,
  passed: 430,
  failed: 1,
  errors: 2,
  skipped: 3,
  coverage_percent: 95.3,
} as const

const FULL: DiagnosticFull = {
  ...SHORT,
  tests: [{ name: "test_task.py::test_a", status: "passed" }],
  coverage: [{ file: "src/a.py", stmts: 10, miss: 1, cover: 90, missing: "38" }],
}

const section = (name: string) =>
  within(screen.getByRole("navigation", { name: "Admin sections" })).getByRole("button", { name })

beforeEach(() => logIn())

describe("health", () => {
  it.each([
    ["PostgreSQL DB health", "postgres", { tables: ["tasks", "users"] }, "Tables"],
    ["Mongo DB health", "mongo", { collections: ["tasks", "users"] }, "Collections"],
  ])("%s is one row with three columns", async (name, path, items, header) => {
    server.use(
      http.get(`${API}/admin/health/${path}`, () => HttpResponse.json({ status: "ok", database: "flow", ...items })),
    )
    const user = renderApp("/admin")
    await user.click(section(name))

    await screen.findByRole("table", { name: "Database health" })
    expect(screen.getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual(["Status", "DB name", header])
    expect(tableRows("Database health")).toEqual([["ok", "flow", "tasks, users"]])
    expect(section(name)).toHaveAttribute("aria-current", "page")
  })

  it("shows the error and removes it in another section", async () => {
    server.use(
      http.get(`${API}/admin/health/mongo`, () => HttpResponse.json({ detail: "MongoDB failed" }, { status: 503 })),
      http.get(`${API}/admin/health/postgres`, () => HttpResponse.json({ status: "ok", database: "f", tables: [] })),
    )
    const user = renderApp("/admin")
    await user.click(section("Mongo DB health"))
    expect(await screen.findByRole("alert")).toHaveTextContent("MongoDB failed")

    await user.click(section("PostgreSQL DB health"))
    await screen.findByRole("table", { name: "Database health" })
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })
})

describe("user level", () => {
  async function openDialog() {
    const user = renderApp("/admin")
    await user.click(section("User change level"))
    await screen.findByRole("option", { name: "bob" })
    return user
  }

  beforeEach(() => {
    server.use(http.get(`${API}/users`, () => HttpResponse.json(USERS)))
  })

  it.each([
    ["", null],
    ["Good work", "Good work"],
  ])("is changed; reason '%s'", async (reason, sentReason) => {
    let body: unknown
    server.use(
      http.patch(`${API}/admin/level/bob`, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json({ username: "bob", old_lvl: "Junior", new_lvl: "Senior" })
      }),
    )
    const user = await openDialog()
    expect(screen.getByLabelText("Current level")).toHaveValue("")
    await user.selectOptions(screen.getByLabelText("Username"), "bob")
    expect(screen.getByLabelText("Current level")).toHaveValue("Junior")
    // Admin cannot be assigned
    const newLevel = screen.getByLabelText("New level")
    expect(within(newLevel).queryByRole("option", { name: "Admin" })).not.toBeInTheDocument()
    await user.selectOptions(newLevel, "Senior")
    if (reason) {
      await user.type(screen.getByLabelText("Reason (optional)"), reason)
    }
    await user.click(screen.getByRole("button", { name: "Accept" }))

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument())
    expect(body).toEqual({ lvl: "Senior", reason: sentReason })
    expect(screen.getAllByRole("definition").map((item) => item.textContent)).toEqual(["bob", "Junior", "Senior"])
  })

  it("shows the error of the backend", async () => {
    server.use(http.patch(`${API}/admin/level/alice`, () => HttpResponse.json({ detail: "x" }, { status: 403 })))
    const user = await openDialog()
    await user.selectOptions(screen.getByLabelText("Username"), "alice")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("You have no permission for this action")
    expect(screen.getByRole("dialog")).toBeInTheDocument()
  })

  it("shows the error when the users are not loaded", async () => {
    server.use(http.get(`${API}/users`, () => HttpResponse.json({}, { status: 500 })))
    const user = renderApp("/admin")
    await user.click(section("User change level"))

    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to load users")
  })
})

describe("checkup", () => {
  it("closes the window at once, shows the progress bar and then the result", async () => {
    let body: unknown
    server.use(
      http.post(`${API}/admin/checkup`, async ({ request }) => {
        body = await request.json()
        await delay(300)
        return HttpResponse.json(SHORT)
      }),
    )
    const user = renderApp("/admin")
    await user.click(section("Checkup start"))
    await user.selectOptions(await screen.findByLabelText("Category"), "Tasks")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(await screen.findByRole("progressbar", { name: "Running tests" })).toBeInTheDocument()
    expect(screen.queryByRole("table")).not.toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument())

    // the second click does not start one more checkup
    await user.click(section("Checkup start"))
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()

    await screen.findByRole("table", { name: "Checkup results" })
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument()
    expect(body).toEqual({ category: "Tasks", response_type: "Short" })
    const rows = tableRows("Checkup results")
    expect(rows).toHaveLength(1)
    expect(rows[0]).toEqual(["abc", "All", expect.stringContaining("15:30:05"), "8.1", "430", "1", "2", "3", "95.3"])
    expect(screen.queryByRole("table", { name: "Tests" })).not.toBeInTheDocument()
  })

  it("Full shows the tests and the coverage", async () => {
    server.use(http.post(`${API}/admin/checkup`, () => HttpResponse.json(FULL)))
    const user = renderApp("/admin")
    await user.click(section("Checkup start"))
    await user.selectOptions(await screen.findByLabelText("Response type"), "Full")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    await screen.findByRole("table", { name: "Tests" })
    expect(tableRows("Tests")).toEqual([["test_task.py::test_a", "passed"]])
    expect(tableRows("Coverage")).toEqual([["src/a.py", "10", "1", "90", "38"]])
  })

  it("shows the error", async () => {
    server.use(http.post(`${API}/admin/checkup`, () => HttpResponse.json({ detail: "No results" }, { status: 500 })))
    const user = renderApp("/admin")
    await user.click(section("Checkup start"))
    await user.click(await screen.findByRole("button", { name: "Accept" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("No results")
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument()
  })
})

describe("checkup results", () => {
  it("are loaded since the date", async () => {
    const dates: (string | null)[] = []
    server.use(
      http.get(`${API}/admin/checkup`, ({ request }) => {
        dates.push(new URL(request.url).searchParams.get("from"))
        return HttpResponse.json(dates.length === 1 ? [FULL, { ...FULL, id: "def" }] : [])
      }),
    )
    const user = renderApp("/admin")
    await user.click(section("Checkup results"))
    await screen.findByRole("table", { name: "Checkup results" })
    expect(tableRows("Checkup results").map(([id]) => id)).toEqual(["abc", "def"])

    fireEvent.change(screen.getByLabelText("Results since:"), { target: { value: "2026-11-01" } })
    expect(await screen.findByText("No records")).toBeInTheDocument()
    const weekAgo = new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
    expect(dates).toEqual([weekAgo, "2026-11-01"])
  })

  it("show the error", async () => {
    server.use(http.get(`${API}/admin/checkup`, () => HttpResponse.json({}, { status: 503 })))
    const user = renderApp("/admin")
    await user.click(section("Checkup results"))

    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to load checkup results")
  })
})
