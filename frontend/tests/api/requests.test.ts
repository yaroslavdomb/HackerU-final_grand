import { http, HttpResponse } from "msw"
import { beforeEach, expect, it, vi } from "vitest"

import * as admin from "@/api/admin"
import * as auth from "@/api/auth"
import { apiClient } from "@/api/client"
import * as tasks from "@/api/tasks"
import { generateTestData } from "@/api/testData"
import * as users from "@/api/users"
import { API, server } from "../server"

type Sent = { method: string; url: string; body: unknown }

let sent: Sent | null

beforeEach(() => {
  sent = null
  server.use(
    http.all(`${API}/*`, async ({ request }) => {
      const text = await request.text()
      sent = {
        method: request.method,
        url: request.url.replace(API, ""),
        body: text ? JSON.parse(text) : null,
      }
      return HttpResponse.json({ answer: 1 })
    }),
  )
})

const REGISTRATION = { username: "bob", name: "Bob", surname: "Brown", phone: "+97250", email: "b@b.com", password: "p" }
const NEW_TASK = { title: "t", owner: 1, content: "c", severity: 1, deadline: null, status: "opened" } as const
const TEST_DATA = { users_count: 4, tasks_per_user: 5, actions_per_user: 6, should_clean_db_before: true }
const LEVEL = { lvl: "Senior", reason: null } as const
const CHECKUP = { category: "All", response_type: "Full" } as const

it.each<[string, () => Promise<unknown>, string, string, unknown]>([
  ["login", () => auth.login("bob", "p"), "POST", "/auth/login", { username: "bob", password: "p" }],
  ["register", () => auth.register(REGISTRATION), "POST", "/auth/register", REGISTRATION],
  ["getUsers", () => users.getUsers(), "GET", "/users", null],
  [
    "getUserProfile",
    () => users.getUserProfile("a/b", new Date("2026-12-01T00:00:00Z")),
    "GET",
    "/users/a%2Fb/profile?activity_since=2026-12-01T00:00:00.000Z",
    null,
  ],
  ["getTasks", () => tasks.getTasks(50), "GET", "/tasks/?limit=25&offset=50", null],
  ["getTask", () => tasks.getTask(3), "GET", "/tasks/3", null],
  ["createTask", () => tasks.createTask(NEW_TASK), "POST", "/tasks/", NEW_TASK],
  ["changeTask", () => tasks.changeTask(3, { severity: 2 }), "PATCH", "/tasks/3", { severity: 2 }],
  ["deleteTask", () => tasks.deleteTask(3), "DELETE", "/tasks/3", null],
  ["getTaskChanges", () => tasks.getTaskChanges(3), "GET", "/tasks/3/changes", null],
  ["generateTestData", () => generateTestData(TEST_DATA), "POST", "/admin/gen-data", TEST_DATA],
  ["checkPostgres", () => admin.checkPostgres(), "GET", "/admin/health/postgres", null],
  ["checkMongo", () => admin.checkMongo(), "GET", "/admin/health/mongo", null],
  ["changeUserLevel", () => admin.changeUserLevel("a/b", LEVEL), "PATCH", "/admin/level/a%2Fb", LEVEL],
  ["startCheckup", () => admin.startCheckup(CHECKUP), "POST", "/admin/checkup", CHECKUP],
  ["getCheckupResults", () => admin.getCheckupResults("2026-12-01"), "GET", "/admin/checkup?from=2026-12-01", null],
  ["getCheckupResults without a date", () => admin.getCheckupResults(""), "GET", "/admin/checkup", null],
])("%s", async (_name, call, method, url, body) => {
  await call()

  expect({ ...sent, url: decodeURIComponent(sent?.url ?? "") }).toEqual({ method, url: decodeURIComponent(url), body })
  // the user name stays one part of the path
  if (url.includes("%2F")) {
    expect(sent?.url).toContain("a%2Fb")
  }
})

it("importTasks sends the file", async () => {
  const post = vi.spyOn(apiClient, "post").mockResolvedValue({})
  const file = new File(["title"], "tasks.csv")
  await tasks.importTasks(file)

  const [url, formData] = post.mock.calls[0]
  expect(url).toBe("/api/v1/tasks/import")
  expect((formData as FormData).get("file")).toBe(file)
})
