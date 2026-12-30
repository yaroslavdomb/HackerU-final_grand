import axios from "axios"

import type { ActionLog } from "@/api/users"

export const TABLE_CLASS =
  "card-table [&_td]:border-x [&_td]:border-x-black [&_th]:border-x [&_th]:border-x-black " +
  "[&_td]:whitespace-normal [&_td]:wrap-anywhere [&_th]:whitespace-normal"
/** Tablets only: a table with many columns scrolls sideways instead of squeezing them. */
export const WIDE_TABLE_CLASS = `${TABLE_CLASS} md:max-lg:min-w-4xl`
export const TABLE_HEADER_ROW_CLASS = "bg-yellow-100 hover:bg-yellow-100 [&_th]:text-black"
export const ROW_CLASS = "hover:bg-transparent even:bg-blue-100 even:hover:bg-blue-100"

export const TAB_CLASS =
  "rounded-md border border-gray-500 text-gray-700 hover:bg-transparent hover:text-gray-700 active:bg-transparent active:text-gray-700 " +
  "data-active:rounded-[calc(var(--radius-md)-1px)] data-active:not-last:rounded-b-none data-active:border-0 data-active:bg-yellow-200 data-active:font-bold data-active:text-black " +
  "data-active:hover:bg-yellow-200 data-active:hover:text-black data-active:active:bg-yellow-200 data-active:active:text-black"

export const TASK_COLUMNS = [
  { key: "id", label: "ID" },
  { key: "title", label: "Title" },
  { key: "content", label: "Content" },
  { key: "status", label: "Status" },
  { key: "severity", label: "Severity" },
  { key: "owner", label: "Owner" },
  { key: "created_by", label: "Created by" },
  { key: "created_at", label: "Created at" },
  { key: "started_at", label: "Started at" },
  { key: "finished_at", label: "Finished at" },
  { key: "deadline", label: "Deadline" },
] as const

export type TaskColumn = (typeof TASK_COLUMNS)[number]["key"]

/** Local date and time in the format of <input type="datetime-local">, with or without seconds. */
export function toDateTimeLocal(date: Date, withSeconds = false): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60 * 1000)
  return local.toISOString().slice(0, withSeconds ? 19 : 16)
}

/** Local date and time, accurate to the second. */
export function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString(undefined, { hourCycle: "h23" }) : ""
}

/** Local date and local time (24 hours, accurate to the second) as separate texts. */
export function formatDateParts(value: string | null): [string, string] {
  if (!value) {
    return ["", ""]
  }
  const date = new Date(value)
  return [date.toLocaleDateString(), date.toLocaleTimeString(undefined, { hourCycle: "h23" })]
}

export function errDetailsText(activity: ActionLog): string | null {
  if (activity.err_details === null || typeof activity.err_details === "string") {
    return activity.err_details
  }
  return JSON.stringify(activity.err_details)
}

/** Text of a failed request: the backend detail, or a common message. */
export function requestErrorText(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error) || !error.response) {
    return "Server is unavailable, try again later"
  }
  const { status, data } = error.response
  if (status === 403) {
    return "You have no permission for this action"
  }
  if (typeof data?.detail === "string") {
    return data.detail
  }
  if (Array.isArray(data?.detail)) {
    return data.detail.map((item: { msg?: string }) => item.msg).join("; ")
  }
  return fallback
}
