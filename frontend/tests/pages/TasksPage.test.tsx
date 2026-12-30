import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import { http, HttpResponse } from "msw"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as tasksApi from "@/api/tasks"
import type { Task } from "@/api/users"
import { USERS, logIn, makeLog, makeTask, renderApp, tableRows } from "../helpers"
import { API, server } from "../server"

/** Answers of GET /tasks/ by pages, like the backend with limit and offset. */
function serveTasks(all: Task[]) {
  server.use(
    http.get(`${API}/tasks/`, ({ request }) => {
      const params = new URL(request.url).searchParams
      const offset = Number(params.get("offset"))
      const limit = Number(params.get("limit"))
      return HttpResponse.json({
        tasks: all.slice(offset, offset + limit),
        page_info: { has_more: offset + limit < all.length },
      })
    }),
  )
}

const ids = () => tableRows("Tasks").map(([id]) => Number(id))
const dialogClosed = () => waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument())

async function openTasks() {
  const user = renderApp("/tasks")
  await screen.findByRole("button", { name: "Edit task 1" })
  return user
}

beforeEach(() => {
  logIn("alice", "TeamLead")
  serveTasks([
    makeTask({ id: 1, title: "B", severity: 5 }),
    makeTask({ id: 2, title: "A", severity: 9, started_at: "2026-12-05T15:30:05Z" }),
    makeTask({ id: 3, title: "C", severity: 5 }),
  ])
})

describe("table", () => {
  it("shows one row per task, date and 24-hour time", async () => {
    await openTasks()

    expect(ids()).toEqual([1, 2, 3])
    expect(tableRows("Tasks")[0].slice(0, 7)).toEqual(["1", "B", "Login fails", "pending", "5", "2", "3"])
    expect(tableRows("Tasks")[1][8]).toMatch(/2026.*15:30:05$/)
  })

  it("is sorted by the chosen column, then by ID", async () => {
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Sort by Severity descending" }))
    expect(ids()).toEqual([2, 1, 3])
    expect(screen.getByRole("columnheader", { name: /Severity/ })).toHaveAttribute("aria-sort", "descending")

    await user.click(screen.getByRole("button", { name: "Sort by Title ascending" }))
    expect(ids()).toEqual([2, 1, 3])
    await user.click(screen.getByRole("button", { name: "Sort by Title descending" }))
    expect(ids()).toEqual([3, 1, 2])
  })

  it("Load more adds the next tasks and disappears at the end", async () => {
    serveTasks(Array.from({ length: 30 }, (_, index) => makeTask({ id: index + 1 })))
    const user = await openTasks()
    expect(ids()).toHaveLength(25)

    await user.click(screen.getByRole("button", { name: "Load more" }))
    await waitFor(() => expect(ids()).toHaveLength(30))
    expect(new Set(ids()).size).toBe(30)
    expect(screen.queryByRole("button", { name: "Load more" })).not.toBeInTheDocument()
  })

  it("Load more keeps the loaded tasks on an error", async () => {
    serveTasks(Array.from({ length: 30 }, (_, index) => makeTask({ id: index + 1 })))
    const user = await openTasks()
    server.use(http.get(`${API}/tasks/`, () => HttpResponse.json({}, { status: 500 })))
    await user.click(screen.getByRole("button", { name: "Load more" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to load tasks")
    expect(ids()).toHaveLength(25)
  })

  it("shows No records without tasks", async () => {
    serveTasks([])
    renderApp("/tasks")

    expect(await screen.findByText("No records")).toBeInTheDocument()
  })

  it("shows the error when the tasks are not loaded", async () => {
    server.use(http.get(`${API}/tasks/`, () => HttpResponse.json({ detail: "x" }, { status: 403 })))
    renderApp("/tasks")

    expect(await screen.findByRole("alert")).toHaveTextContent("You have no permission for this action")
  })
})

describe("new task", () => {
  beforeEach(() => {
    server.use(http.get(`${API}/users`, () => HttpResponse.json(USERS)))
  })

  it("is created with the owner from the list, then the table is reloaded", async () => {
    let body: unknown
    server.use(
      http.post(`${API}/tasks/`, async ({ request }) => {
        body = await request.json()
        serveTasks([makeTask({ id: 1 }), makeTask({ id: 4 })])
        return HttpResponse.json({ id: 4 }, { status: 201 })
      }),
    )
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Add new" }))
    await screen.findByRole("option", { name: "7" })
    const owner = screen.getByLabelText("Owner (user ID)")
    // IDs of the existing users, in ascending order
    expect(within(owner).getAllByRole("option").map((option) => option.textContent)).toEqual(["", "7", "12"])

    await user.type(screen.getByLabelText("Title"), "New")
    await user.selectOptions(owner, "7")
    await user.type(screen.getByLabelText("Content"), "Text")
    await user.selectOptions(screen.getByLabelText("Status"), "opened")
    fireEvent.change(screen.getByLabelText("Deadline"), { target: { value: "2027-01-01T10:00:00" } })
    await user.click(screen.getByRole("button", { name: "Accept" }))

    await dialogClosed()
    expect(body).toEqual({
      title: "New",
      owner: 7,
      content: "Text",
      severity: 0,
      status: "opened",
      deadline: "2027-01-01T10:00:00.000Z",
    })
    await waitFor(() => expect(ids()).toEqual([1, 4]))
  })

  it("is not sent without the owner", async () => {
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Add new" }))
    await user.type(await screen.findByLabelText("Content"), "Text")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(screen.getByLabelText("Owner (user ID)")).toBeInvalid()
    expect(screen.getByRole("dialog")).toBeInTheDocument()
  })

  it("shows the error of the backend and keeps the form", async () => {
    let body: unknown
    server.use(
      http.post(`${API}/tasks/`, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json({ detail: "Was not able to create a new task" }, { status: 400 })
      }),
    )
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Add new" }))
    await screen.findByRole("option", { name: "7" })
    await user.selectOptions(screen.getByLabelText("Owner (user ID)"), "7")
    await user.type(screen.getByLabelText("Content"), "Text")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("Was not able to create a new task")
    expect(screen.getByLabelText("Content")).toHaveValue("Text")
    expect(body).toMatchObject({ deadline: null })
  })

  it("shows the error when the users are not loaded", async () => {
    server.use(http.get(`${API}/users`, () => HttpResponse.json({}, { status: 500 })))
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Add new" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to load users")
  })
})

describe("edit", () => {
  it("shows the current state and sends only the changed fields", async () => {
    let body: unknown
    server.use(
      http.patch(`${API}/tasks/2`, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json(null)
      }),
      http.get(`${API}/tasks/2`, () => HttpResponse.json(makeTask({ id: 2, title: "A", severity: 1 }))),
    )
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Edit task 2" }))
    expect(await screen.findByLabelText("Title")).toHaveValue("A")
    expect(screen.getByLabelText("Owner (user ID)")).toHaveValue(2)
    expect(screen.getByLabelText("Status")).toHaveValue("pending")
    expect((screen.getByLabelText("Started at") as HTMLInputElement).value).toMatch(/^2026-12-05T15:30:05/)

    const severity = screen.getByLabelText(/^Severity/)
    await user.clear(severity)
    await user.type(severity, "1")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    await dialogClosed()
    expect(body).toEqual({ severity: 1 })
    expect(tableRows("Tasks")[1][4]).toBe("1")
  })

  it("sends every field when all of them are changed", async () => {
    let body: unknown
    server.use(
      http.patch(`${API}/tasks/1`, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json(null)
      }),
      http.get(`${API}/tasks/1`, () => HttpResponse.json(makeTask())),
    )
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Edit task 1" }))
    await screen.findByRole("dialog")
    for (const [label, value] of [
      ["Title", "T"],
      ["Owner (user ID)", "9"],
      ["Content", "C"],
      ["Status", "closed"],
      ["Deadline", "2027-01-03T00:00:00"],
      ["Started at", "2027-01-01T00:00:00"],
      ["Finished at", "2027-01-02T00:00:00"],
    ]) {
      fireEvent.change(screen.getByLabelText(label), { target: { value } })
    }
    await user.click(screen.getByRole("button", { name: "Accept" }))

    await dialogClosed()
    expect(body).toEqual({
      title: "T",
      owner: 9,
      content: "C",
      status: "closed",
      deadline: "2027-01-03T00:00:00.000Z",
      started_at: "2027-01-01T00:00:00.000Z",
      finished_at: "2027-01-02T00:00:00.000Z",
    })
  })

  it("Accept without changes sends nothing", async () => {
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Edit task 1" }))
    await user.click(await screen.findByRole("button", { name: "Accept" }))

    await dialogClosed()
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })

  it.each(["Discard", "Close"])("%s changes nothing", async (name) => {
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Edit task 1" }))
    await user.type(await screen.findByLabelText("Title"), "changed")
    await user.click(screen.getByRole("button", { name }))

    await dialogClosed()
    expect(tableRows("Tasks")[0][1]).toBe("B")
  })

  it("shows the error of the backend", async () => {
    server.use(http.patch(`${API}/tasks/1`, () => HttpResponse.json({ detail: "Bad date" }, { status: 400 })))
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Edit task 1" }))
    await user.type(await screen.findByLabelText("Title"), "changed")
    await user.click(screen.getByRole("button", { name: "Accept" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("Bad date")
    await user.click(screen.getByRole("button", { name: "Discard" }))
    await dialogClosed()
    expect(tableRows("Tasks")[0][1]).toBe("B")
  })
})

describe("delete", () => {
  it("Yes deletes the task", async () => {
    server.use(http.delete(`${API}/tasks/2`, () => new HttpResponse(null, { status: 204 })))
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Delete task 2" }))
    expect(await screen.findByText("Are you sure you want to delete this task?")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Yes" }))

    await dialogClosed()
    expect(ids()).toEqual([1, 3])
  })

  it("No keeps the task", async () => {
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Delete task 2" }))
    await user.click(await screen.findByRole("button", { name: "No" }))

    await dialogClosed()
    expect(ids()).toEqual([1, 2, 3])
  })

  it("keeps the task on an error", async () => {
    server.use(http.delete(`${API}/tasks/2`, () => HttpResponse.json({ detail: "x" }, { status: 403 })))
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Delete task 2" }))
    await user.click(await screen.findByRole("button", { name: "Yes" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("You have no permission for this action")
    await user.click(screen.getByRole("button", { name: "No" }))
    await dialogClosed()
    expect(ids()).toEqual([1, 2, 3])
  })
})

describe("history", () => {
  const DAYS = ["2026-12-10", "2026-12-11", "2026-12-12"]

  it.each([
    ["", "", DAYS],
    ["2026-12-11T00:00:00", "", DAYS.slice(1)],
    ["", "2026-12-11T00:00:00", DAYS.slice(0, 2)],
    ["2026-12-10T12:00:00", "2026-12-11T12:00:00", [DAYS[1]]],
    ["2026-12-20T00:00:00", "", []],
  ])("from '%s' till '%s'", async (from, till, expected) => {
    server.use(
      http.get(`${API}/tasks/1/changes`, () =>
        HttpResponse.json(DAYS.map((day) => makeLog({ executed_at: `${day}T00:00:00Z`, input: { day } }))),
      ),
    )
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Changes of task 1" }))
    fireEvent.change(await screen.findByLabelText("From"), { target: { value: from } })
    fireEvent.change(screen.getByLabelText("Till"), { target: { value: till } })
    await user.click(screen.getByRole("button", { name: "Accept" }))

    await screen.findByRole("table", { name: "Changes of task 1" })
    const rows = tableRows("Changes of task 1")
    if (expected.length === 0) {
      expect(rows).toEqual([["No records"]])
    } else {
      expect(rows.map((row) => row[2])).toEqual(expected.map((day) => JSON.stringify({ day })))
    }

    // both the cross and the button are named Close
    await user.click(screen.getAllByRole("button", { name: "Close" })[0])
    await dialogClosed()
  })

  it("shows the error", async () => {
    server.use(http.get(`${API}/tasks/1/changes`, () => HttpResponse.json({ detail: "x" }, { status: 403 })))
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Changes of task 1" }))
    await user.click(await screen.findByRole("button", { name: "Accept" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("You have no permission for this action")
  })
})

describe("import and export", () => {
  const FILE = new File(["title,owner,content"], "tasks.csv", { type: "text/csv" })

  it("imports the file and reloads the table", async () => {
    const importTasks = vi.spyOn(tasksApi, "importTasks").mockImplementation(async () => {
      serveTasks([makeTask({ id: 1 }), makeTask({ id: 9 })])
    })
    const user = await openTasks()
    await user.upload(screen.getByLabelText("CSV file to import"), FILE)

    await waitFor(() => expect(ids()).toEqual([1, 9]))
    expect(importTasks).toHaveBeenCalledExactlyOnceWith(FILE)
  })

  it("shows the import error", async () => {
    server.use(http.post(`${API}/tasks/import`, () => HttpResponse.json({ detail: "line 2: bad" }, { status: 400 })))
    const user = await openTasks()
    await user.upload(screen.getByLabelText("CSV file to import"), FILE)

    expect(await screen.findByRole("alert")).toHaveTextContent("line 2: bad")
  })

  it("Import opens the choice of the file", async () => {
    const user = await openTasks()
    const click = vi.spyOn(screen.getByLabelText("CSV file to import"), "click")
    await user.click(screen.getByRole("button", { name: "Import" }))

    expect(click).toHaveBeenCalledOnce()
  })

  it("downloads the export as tasks.csv", async () => {
    server.use(http.get(`${API}/tasks/export`, () => new HttpResponse("id,title", { headers: { "Content-Type": "text/csv" } })))
    // jsdom has no object URLs and does not download files
    URL.createObjectURL = vi.fn(() => "blob:tasks")
    URL.revokeObjectURL = vi.fn()
    let downloaded: string | null = null
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      downloaded = `${this.href} ${this.download}`
    })
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Export" }))

    await waitFor(() => expect(downloaded).toBe("blob:tasks tasks.csv"))
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:tasks")
  })

  it("shows the export error", async () => {
    server.use(http.get(`${API}/tasks/export`, () => HttpResponse.json({ detail: "x" }, { status: 403 })))
    const user = await openTasks()
    await user.click(screen.getByRole("button", { name: "Export" }))

    expect(await screen.findByRole("alert")).toHaveTextContent("You have no permission for this action")
  })
})
