import { screen, waitFor } from "@testing-library/react"
import { http, HttpResponse } from "msw"
import { expect, it } from "vitest"

import { logIn, renderApp } from "../helpers"
import { API, server } from "../server"

async function openDialog() {
  logIn()
  const user = renderApp("/main")
  await user.click(screen.getByRole("button", { name: "Test data generation" }))
  await screen.findByRole("dialog", { name: "Test data generation" })
  return user
}

it.each([false, true])("sends the form and closes the window; clean DB: %s", async (shouldClean) => {
  let body: unknown
  server.use(
    http.post(`${API}/admin/gen-data`, async ({ request }) => {
      body = await request.json()
      return HttpResponse.json({ users: ["bob"] }, { status: 201 })
    }),
  )
  const user = await openDialog()
  const users = screen.getByLabelText(/^Users/)
  await user.clear(users)
  await user.type(users, "12")
  // the dangerous flag is off by default
  expect(screen.getByLabelText("Should clean DB before")).not.toBeChecked()
  if (shouldClean) {
    await user.click(screen.getByLabelText("Should clean DB before"))
  }
  await user.click(screen.getByRole("button", { name: "Generate" }))

  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument())
  expect(body).toEqual({
    users_count: 12,
    tasks_per_user: 5,
    actions_per_user: 5,
    should_clean_db_before: shouldClean,
  })
})

it("stays open and shows the error", async () => {
  server.use(http.post(`${API}/admin/gen-data`, () => HttpResponse.json({ detail: "x" }, { status: 403 })))
  const user = await openDialog()
  await user.click(screen.getByRole("button", { name: "Generate" }))

  expect(await screen.findByRole("alert")).toHaveTextContent("You have no permission for this action")
  expect(screen.getByRole("dialog")).toBeInTheDocument()
})

it.each(["Cancel", "Close"])("%s closes the window and generates nothing", async (name) => {
  // a request would fail the test: there is no prepared answer
  const user = await openDialog()
  await user.click(screen.getByRole("button", { name }))

  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument())
})

it("sends nothing when a number is out of the limits", async () => {
  const user = await openDialog()
  const users = screen.getByLabelText(/^Users/)
  await user.clear(users)
  await user.type(users, "13")
  await user.click(screen.getByRole("button", { name: "Generate" }))

  expect(users).toBeInvalid()
  expect(screen.getByRole("dialog")).toBeInTheDocument()
})
