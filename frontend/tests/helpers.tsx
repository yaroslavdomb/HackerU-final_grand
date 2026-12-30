import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import App from "@/App"
import type { ActionLog, Task, UserLevel, UserLevelInfo, UserProfile } from "@/api/users"
import { setToken } from "@/auth/token"

const HOUR_SEC = 60 * 60

/** JWT with the payload of produce_new_token in backend/src/core/security.py; the signature is fake. */
export function makeToken({ username = "alice", lvl = "Admin", expiresInSec = HOUR_SEC } = {}): string {
  const payload = { username, lvl, exp: Math.floor(Date.now() / 1000) + expiresInSec }
  return ["header", btoa(JSON.stringify(payload)), "signature"].join(".")
}

export function logIn(username = "alice", lvl: UserLevel = "Admin"): void {
  setToken(makeToken({ username, lvl }))
}

/** Opens the whole application at the path. */
export function renderApp(path: string) {
  window.history.pushState(null, "", path)
  render(<App />)
  return userEvent.setup()
}

export function makeTask(values: Partial<Task> = {}): Task {
  return {
    id: 1,
    title: "Fix login",
    owner: 2,
    content: "Login fails",
    created_at: "2026-12-01T08:00:00Z",
    created_by: 3,
    started_at: null,
    finished_at: null,
    severity: 5,
    deadline: null,
    status: "pending",
    ...values,
  }
}

export function makeLog(values: Partial<ActionLog> = {}): ActionLog {
  return {
    method: "PATCH",
    path: "/api/v1/tasks/1",
    query_params: null,
    input: { severity: 7 },
    err_details: null,
    status_code: 200,
    executed_at: "2026-12-10T10:00:00Z",
    user_name: "alice",
    user_level: "Senior",
    clients_metadata: null,
    ...values,
  }
}

export function makeProfile(values: Partial<UserProfile> = {}): UserProfile {
  return {
    id: 7,
    username: "bob",
    name: "Bob",
    surname: "Brown",
    phone: "+972501234567",
    email: "bob@example.com",
    created_at: "2026-12-01T08:00:00Z",
    lvl: "Junior",
    owner_of: [],
    creator_of: [],
    activity_since: "2026-12-01T00:00:00Z",
    user_activities: [],
    admin_activities: [],
    ...values,
  }
}

export const USERS: UserLevelInfo[] = [
  { id: 12, username: "alice", lvl: "Admin" },
  { id: 7, username: "bob", lvl: "Junior" },
]

/** Texts of the cells of every body row of the table. */
export function tableRows(name: string): string[][] {
  const [, ...rows] = within(screen.getByRole("table", { name })).getAllByRole("row")
  return rows.map((row) => within(row).getAllByRole("cell").map((cell) => cell.textContent ?? ""))
}
