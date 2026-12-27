import type { Task } from "@/api/users"
import type { TaskColumn } from "@/lib/view"

export type SortDirection = "asc" | "desc"
export type SortValue = string | number | null
export type SortState<K extends string> = { key: K; direction: SortDirection }

const TASK_DATE_COLUMNS: ReadonlySet<TaskColumn> = new Set(["created_at", "started_at", "finished_at", "deadline"])

export function toTime(value: string | null): number | null {
  return value ? Date.parse(value) : null
}

export function getTaskValue(task: Task, key: TaskColumn): SortValue {
  const value = task[key]
  return TASK_DATE_COLUMNS.has(key) ? toTime(value as string | null) : value
}

/** Compares two values; numbers as numbers, text alphabetically. */
function compareValues(a: SortValue, b: SortValue): number {
  if (typeof a === "number" && typeof b === "number") {
    return a - b
  }
  return String(a).localeCompare(String(b))
}

/** Sorted copy of the rows; empty values always go last, equal values are ordered by the tie key ascending. */
export function sortRows<T, K extends string>(
  rows: T[],
  sort: SortState<K>,
  tieKey: K,
  getValue: (row: T, key: K) => SortValue,
): T[] {
  const sign = sort.direction === "asc" ? 1 : -1
  return [...rows].sort((rowA, rowB) => {
    const a = getValue(rowA, sort.key)
    const b = getValue(rowB, sort.key)
    if (a === null || a === "" || b === null || b === "") {
      const aEmpty = a === null || a === ""
      const bEmpty = b === null || b === ""
      if (aEmpty !== bEmpty) {
        return aEmpty ? 1 : -1
      }
    } else {
      const result = compareValues(a, b) * sign
      if (result !== 0) {
        return result
      }
    }
    return compareValues(getValue(rowA, tieKey), getValue(rowB, tieKey))
  })
}
