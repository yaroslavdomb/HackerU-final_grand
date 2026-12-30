import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import { http, HttpResponse } from "msw"
import { beforeEach, describe, expect, it } from "vitest"

import { USERS, logIn, makeLog, makeProfile, makeTask, renderApp, tableRows } from "../helpers"
import { API, server } from "../server"

const PROFILE_PATH = "/users/bob/profile"

let requests: URL[]

beforeEach(() => {
  requests = []
  logIn("alice", "Junior")
  server.use(
    http.get(`${API}/users`, () => HttpResponse.json(USERS)),
    http.get(`${API}/users/:username/profile`, ({ request, params }) => {
      requests.push(new URL(request.url))
      return HttpResponse.json(
        makeProfile({
          username: String(params.username),
          email: `${String(params.username)}@example.com`,
          owner_of: [makeTask({ id: 2, title: "Owned" }), makeTask({ id: 1, title: "Owned too" })],
          creator_of: [makeTask({ id: 3, title: "Created" })],
          user_activities: [
            makeLog({ path: "/later", executed_at: "2026-12-11T00:00:00Z" }),
            makeLog({ path: "/earlier", err_details: "Forbidden" }),
          ],
          admin_activities: [makeLog({ path: "/api/v1/admin/level/x" })],
        }),
      )
    }),
  )
})

const section = (name: string) =>
  within(screen.getByRole("navigation", { name: "Profile sections" })).getByRole("button", { name })

describe("choice of the user", () => {
  it("Profile in the menubar opens the profile of the selected user", async () => {
    const user = renderApp("/main")
    await user.click(screen.getByRole("button", { name: "Profile" }))
    await screen.findByRole("option", { name: "bob" })
    await user.selectOptions(screen.getByLabelText("Username"), "bob")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(await screen.findByText("bob@example.com")).toBeInTheDocument()
    expect(window.location.pathname).toBe(PROFILE_PATH)
    expect(screen.getByRole("heading", { name: "Statistics for: bob" })).toBeInTheDocument()
  })

  it("Select user in the sidebar replaces the user", async () => {
    const user = renderApp(PROFILE_PATH)
    await screen.findByText("bob@example.com")
    await user.click(section("Select user"))
    await screen.findByRole("option", { name: "alice" })
    await user.selectOptions(screen.getByLabelText("Username"), "alice")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(await screen.findByText("alice@example.com")).toBeInTheDocument()
    expect(screen.queryByText("bob@example.com")).not.toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Statistics for: alice" })).toBeInTheDocument()
  })

  it("Decline stays on the page", async () => {
    const user = renderApp("/main")
    await user.click(screen.getByRole("button", { name: "Profile" }))
    await user.click(await screen.findByRole("button", { name: "Decline" }))

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument())
    expect(window.location.pathname).toBe("/main")
  })

  it("Accept without a user does nothing", async () => {
    const user = renderApp("/main")
    await user.click(screen.getByRole("button", { name: "Profile" }))
    await user.click(await screen.findByRole("button", { name: "Accept" }))

    expect(screen.getByRole("dialog")).toBeInTheDocument()
    expect(window.location.pathname).toBe("/main")
  })

  it("shows the error when the list is not loaded", async () => {
    server.use(http.get(`${API}/users`, () => HttpResponse.json({}, { status: 500 })))
    const user = renderApp("/main")
    await user.click(screen.getByRole("button", { name: "Profile" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to load users")
  })
})

describe("sections", () => {
  it("show the data of the user", async () => {
    const user = renderApp(PROFILE_PATH)
    await screen.findByText("bob@example.com")
    expect(section("Profile")).toHaveAttribute("aria-current", "page")

    await user.click(section("Activity as user"))
    expect(tableRows("Activity as user").map((row) => row[2])).toEqual(["/earlier", "/later"])

    await user.click(section("Activity as admin"))
    expect(tableRows("Activity as admin").map((row) => row[2])).toEqual(["/api/v1/admin/level/x"])

    await user.click(section("Owner of"))
    expect(tableRows("Tasks the user is responsible for").map((row) => row[1])).toEqual(["Owned too", "Owned"])

    await user.click(section("Creator of"))
    expect(tableRows("Tasks the user created").map((row) => row[1])).toEqual(["Created"])
  })

  it("activities are sorted by the chosen column", async () => {
    const user = renderApp(PROFILE_PATH)
    await screen.findByText("bob@example.com")
    await user.click(section("Activity as user"))

    await user.click(screen.getByRole("button", { name: "Sort by Path descending" }))
    expect(tableRows("Activity as user").map((row) => row[2])).toEqual(["/later", "/earlier"])

    // the record without an error goes last
    await user.click(screen.getByRole("button", { name: "Sort by Error details descending" }))
    expect(tableRows("Activity as user").map((row) => row[5])).toEqual(["Forbidden", ""])
  })

  it("show No records when there is no data", async () => {
    server.use(http.get(`${API}/users/bob/profile`, () => HttpResponse.json(makeProfile())))
    const user = renderApp(PROFILE_PATH)
    await screen.findByText("bob@example.com")

    for (const name of ["Activity as user", "Owner of"]) {
      await user.click(section(name))
      expect(screen.getByText("No records")).toBeInTheDocument()
    }
  })
})

it("Activity since: the last 7 days by default, a new date reloads the profile", async () => {
  const user = renderApp(PROFILE_PATH)
  await screen.findByText("bob@example.com")
  const since = Date.parse(requests[0].searchParams.get("activity_since") ?? "")
  const days = (Date.now() - since) / (24 * 60 * 60 * 1000)
  expect(days).toBeCloseTo(7, 1)

  expect(screen.queryByLabelText("Activity since:")).not.toBeInTheDocument()
  await user.click(section("Activity as user"))
  fireEvent.change(screen.getByLabelText("Activity since:"), { target: { value: "2026-11-01T10:00" } })

  await waitFor(() => expect(requests).toHaveLength(2))
  expect(requests[1].searchParams.get("activity_since")).toBe("2026-11-01T10:00:00.000Z")

  // an empty date is not sent
  fireEvent.change(screen.getByLabelText("Activity since:"), { target: { value: "" } })
  expect(requests).toHaveLength(2)
})

it.each([
  ["403", () => HttpResponse.json({ detail: "x" }, { status: 403 }), "You have no permission to view this profile"],
  ["404", () => HttpResponse.json({ detail: "x" }, { status: 404 }), "User not found"],
  ["500", () => HttpResponse.json({}, { status: 500 }), "Failed to load the profile"],
  ["no server", () => HttpResponse.error(), "Server is unavailable, try again later"],
])("shows the error: %s", async (_name, answer, text) => {
  server.use(http.get(`${API}/users/bob/profile`, answer))
  renderApp(PROFILE_PATH)

  expect(await screen.findByRole("alert")).toHaveTextContent(text)
})
