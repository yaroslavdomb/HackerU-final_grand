import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios"
import { describe, expect, it } from "vitest"

import { errDetailsText, formatDate, formatDateParts, requestErrorText, toDateTimeLocal } from "@/lib/view"
import { makeLog } from "../helpers"

function httpError(status: number, data: unknown): AxiosError {
  const config = { headers: new AxiosHeaders() }
  const response: AxiosResponse = { status, data, statusText: "", headers: {}, config }
  return new AxiosError("failed", undefined, config, null, response)
}

describe("dates", () => {
  it("shows time in the 24-hour format without AM/PM", () => {
    expect(formatDate("2026-12-01T15:30:05Z")).toContain("15:30:05")
    expect(formatDate("2026-12-01T15:30:05Z")).not.toMatch(/[AP]M/i)
  })

  it("shows midnight as 00, not 24", () => {
    expect(formatDate("2026-12-01T00:00:00Z")).toContain("00:00:00")
  })

  it("splits date and time", () => {
    const [date, time] = formatDateParts("2026-12-01T15:30:05Z")

    expect(date).toContain("2026")
    expect(time).toBe("15:30:05")
  })

  it("shows nothing for an empty date", () => {
    expect(formatDate(null)).toBe("")
    expect(formatDateParts(null)).toEqual(["", ""])
  })

  it("formats the value of a datetime-local field", () => {
    const date = new Date("2026-12-01T15:30:05Z")

    expect(toDateTimeLocal(date)).toBe("2026-12-01T15:30")
    expect(toDateTimeLocal(date, true)).toBe("2026-12-01T15:30:05")
  })
})

describe("errDetailsText", () => {
  it.each([
    [null, null],
    ["Token expired", "Token expired"],
    [[{ msg: "too short" }], '[{"msg":"too short"}]'],
  ])("%j -> %j", (err_details, expected) => {
    expect(errDetailsText(makeLog({ err_details }))).toBe(expected)
  })
})

describe("requestErrorText", () => {
  it.each([
    ["no response", new AxiosError("Network Error"), "Server is unavailable, try again later"],
    ["not an axios error", new Error("oops"), "Server is unavailable, try again later"],
    ["403", httpError(403, { detail: "Forbidden" }), "You have no permission for this action"],
    ["text detail", httpError(404, { detail: "Task not found" }), "Task not found"],
    ["list of details", httpError(422, { detail: [{ msg: "a" }, { msg: "b" }] }), "a; b"],
    ["no detail", httpError(500, "Internal Server Error"), "Fallback"],
  ])("%s", (_name, error, expected) => {
    expect(requestErrorText(error, "Fallback")).toBe(expected)
  })
})
