import { describe, expect, it } from "vitest"

import { getTaskValue, sortRows, toTime } from "@/lib/sort"
import { makeTask } from "../helpers"

type Key = Parameters<typeof getTaskValue>[1]

function sortedIds(tasks: ReturnType<typeof makeTask>[], key: Key, direction: "asc" | "desc") {
  return sortRows(tasks, { key, direction }, "id", getTaskValue).map((task) => task.id)
}

describe("sortRows", () => {
  it("sorts numbers as numbers, not as text", () => {
    const tasks = [makeTask({ id: 10 }), makeTask({ id: 9 }), makeTask({ id: 100 })]

    expect(sortedIds(tasks, "id", "asc")).toEqual([9, 10, 100])
    expect(sortedIds(tasks, "id", "desc")).toEqual([100, 10, 9])
  })

  it("sorts text alphabetically", () => {
    const tasks = [makeTask({ id: 1, title: "b" }), makeTask({ id: 2, title: "a" })]

    expect(sortedIds(tasks, "title", "asc")).toEqual([2, 1])
  })

  it("sorts dates by time, not by text", () => {
    // 01:00+03:00 is earlier than 23:00Z of the previous day, although its text is greater
    const tasks = [
      makeTask({ id: 1, deadline: "2026-12-02T01:00:00+03:00" }),
      makeTask({ id: 2, deadline: "2026-12-01T23:00:00Z" }),
    ]

    expect(sortedIds(tasks, "deadline", "asc")).toEqual([1, 2])
  })

  it.each(["asc", "desc"] as const)("puts empty values last: %s", (direction) => {
    const tasks = [
      makeTask({ id: 1, deadline: null }),
      makeTask({ id: 2, deadline: "2026-12-01T00:00:00Z" }),
      makeTask({ id: 3, deadline: null }),
    ]

    expect(sortedIds(tasks, "deadline", direction)).toEqual([2, 1, 3])
  })

  it.each(["asc", "desc"] as const)("orders equal values by ID ascending: %s", (direction) => {
    const tasks = [makeTask({ id: 3 }), makeTask({ id: 1 }), makeTask({ id: 2 })]

    expect(sortedIds(tasks, "severity", direction)).toEqual([1, 2, 3])
  })

  it("does not change the original array", () => {
    const tasks = [makeTask({ id: 2 }), makeTask({ id: 1 })]
    sortedIds(tasks, "id", "asc")

    expect(tasks.map((task) => task.id)).toEqual([2, 1])
  })
})

it("toTime returns null for an empty date", () => {
  expect(toTime(null)).toBeNull()
  expect(toTime("1970-01-01T00:00:01Z")).toBe(1000)
})
