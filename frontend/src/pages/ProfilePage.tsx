import { useEffect, useState, type CSSProperties } from "react"
import axios from "axios"
import { useNavigate, useParams } from "react-router"
import { ChevronDown, ChevronUp } from "lucide-react"

import { getUserProfile, type ActionLog, type Task, type UserProfile } from "@/api/users"
import { clearToken, getTokenPayload } from "@/auth/token"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Sidebar,
  SidebarContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
} from "@/components/ui/sidebar"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

const DAY_MS = 24 * 60 * 60 * 1000

const TABLE_CLASS = "[&_td]:border-x [&_td]:border-x-black [&_th]:border-x [&_th]:border-x-black"
const TABLE_HEADER_ROW_CLASS = "bg-yellow-100 hover:bg-yellow-100 [&_th]:text-black"
const ROW_CLASS = "hover:bg-transparent even:bg-blue-100 even:hover:bg-blue-100"
const PROFILE_ROW_CLASS = `grid grid-cols-[8rem_auto] ${ROW_CLASS}`
const VIEWS = [
  { value: "profile", label: "Profile" },
  { value: "user-activities", label: "Activity as user" },
  { value: "admin-activities", label: "Activity as admin" },
  { value: "owner-of", label: "Owner of" },
  { value: "creator-of", label: "Creator of" },
] as const

type View = (typeof VIEWS)[number]["value"]

const TAB_CLASS =
  "rounded-md border border-gray-200 text-gray-400 hover:bg-transparent hover:text-gray-400 active:bg-transparent active:text-gray-400 " +
  "data-active:bg-yellow-200 data-active:font-bold data-active:text-black " +
  "data-active:hover:bg-yellow-200 data-active:hover:text-black data-active:active:bg-yellow-200 data-active:active:text-black"

/** Local date and time in the format of <input type="datetime-local">. */
function toDateTimeLocal(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60 * 1000)
  return local.toISOString().slice(0, 16)
}

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString() : ""
}

function toErrorMessage(error: unknown): string {
  if (!axios.isAxiosError(error) || !error.response) {
    return "Server is unavailable, try again later"
  }
  const { status, data } = error.response
  if (status === 403) {
    return "You have no permission to view this profile"
  }
  if (status === 404) {
    return "User not found"
  }
  return typeof data?.detail === "string" ? data.detail : "Failed to load the profile"
}

type SortDirection = "asc" | "desc"
type SortValue = string | number | null
type SortState<K extends string> = { key: K; direction: SortDirection }

const TASK_COLUMNS = [
  { key: "id", label: "ID" },
  { key: "title", label: "Title" },
  { key: "status", label: "Status" },
  { key: "severity", label: "Severity" },
  { key: "owner", label: "Owner" },
  { key: "created_by", label: "Created by" },
  { key: "created_at", label: "Created at" },
  { key: "started_at", label: "Started at" },
  { key: "finished_at", label: "Finished at" },
  { key: "deadline", label: "Deadline" },
] as const

type TaskColumn = (typeof TASK_COLUMNS)[number]["key"]

const TASK_DATE_COLUMNS: ReadonlySet<TaskColumn> = new Set(["created_at", "started_at", "finished_at", "deadline"])

const ACTIVITY_COLUMNS = [
  { key: "executed_at", label: "Executed at" },
  { key: "method", label: "Method" },
  { key: "path", label: "Path" },
  { key: "status_code", label: "Status code" },
  { key: "user_level", label: "User level" },
  { key: "err_details", label: "Error details" },
] as const

type ActivityColumn = (typeof ACTIVITY_COLUMNS)[number]["key"]

function toTime(value: string | null): number | null {
  return value ? Date.parse(value) : null
}

function errDetailsText(activity: ActionLog): string | null {
  if (activity.err_details === null || typeof activity.err_details === "string") {
    return activity.err_details
  }
  return JSON.stringify(activity.err_details)
}

function getTaskValue(task: Task, key: TaskColumn): SortValue {
  const value = task[key]
  return TASK_DATE_COLUMNS.has(key) ? toTime(value as string | null) : value
}

function getActivityValue(activity: ActionLog, key: ActivityColumn): SortValue {
  if (key === "executed_at") {
    return toTime(activity.executed_at)
  }
  if (key === "err_details") {
    return errDetailsText(activity)
  }
  return activity[key]
}

/** Compares two values; numbers as numbers, text alphabetically. */
function compareValues(a: SortValue, b: SortValue): number {
  if (typeof a === "number" && typeof b === "number") {
    return a - b
  }
  return String(a).localeCompare(String(b))
}

/** Sorted copy of the rows; empty values always go last, equal values are ordered by the tie key ascending. */
function sortRows<T, K extends string>(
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

function SortableHead<K extends string>({
  column,
  label,
  sort,
  onSort,
}: {
  column: K
  label: string
  sort: SortState<K>
  onSort: (sort: SortState<K>) => void
}) {
  const isActive = sort.key === column
  function renderButton(direction: SortDirection) {
    const isCurrent = isActive && sort.direction === direction
    const Icon = direction === "asc" ? ChevronUp : ChevronDown
    return (
      <button
        type="button"
        className={isCurrent ? "text-black" : "text-gray-400"}
        aria-label={`Sort by ${label} ${direction === "asc" ? "ascending" : "descending"}`}
        aria-pressed={isCurrent}
        onClick={() => onSort({ key: column, direction })}
      >
        <Icon className="size-3" strokeWidth={isCurrent ? 4 : 2} />
      </button>
    )
  }
  return (
    <TableHead aria-sort={isActive ? (sort.direction === "asc" ? "ascending" : "descending") : undefined}>
      <div className="flex items-center gap-1">
        {label}
        <span className="flex flex-col">
          {renderButton("asc")}
          {renderButton("desc")}
        </span>
      </div>
    </TableHead>
  )
}

function TasksTable({ caption, tasks }: { caption: string; tasks: Task[] }) {
  const [sort, setSort] = useState<SortState<TaskColumn>>({ key: "id", direction: "asc" })
  const sortedTasks = sortRows(tasks, sort, "id", getTaskValue)
  return (
    <Table className={TABLE_CLASS} aria-label={caption}>
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          {TASK_COLUMNS.map((column) => (
            <SortableHead key={column.key} column={column.key} label={column.label} sort={sort} onSort={setSort} />
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {sortedTasks.length === 0 ? (
          <TableRow className="hover:bg-transparent">
            <TableCell colSpan={TASK_COLUMNS.length}>No records</TableCell>
          </TableRow>
        ) : (
          sortedTasks.map((task) => (
            <TableRow key={task.id} className={ROW_CLASS}>
              <TableCell>{task.id}</TableCell>
              <TableCell>{task.title}</TableCell>
              <TableCell>{task.status}</TableCell>
              <TableCell>{task.severity}</TableCell>
              <TableCell>{task.owner}</TableCell>
              <TableCell>{task.created_by}</TableCell>
              <TableCell>{formatDate(task.created_at)}</TableCell>
              <TableCell>{formatDate(task.started_at)}</TableCell>
              <TableCell>{formatDate(task.finished_at)}</TableCell>
              <TableCell>{formatDate(task.deadline)}</TableCell>
            </TableRow>
          ))
        )}
      </TableBody>
    </Table>
  )
}

function ActivitiesTable({ caption, activities }: { caption: string; activities: ActionLog[] }) {
  const [sort, setSort] = useState<SortState<ActivityColumn>>({ key: "executed_at", direction: "asc" })
  const sortedActivities = sortRows(activities, sort, "executed_at", getActivityValue)
  return (
    <Table className={TABLE_CLASS} aria-label={caption}>
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          {ACTIVITY_COLUMNS.map((column) => (
            <SortableHead key={column.key} column={column.key} label={column.label} sort={sort} onSort={setSort} />
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {sortedActivities.length === 0 ? (
          <TableRow className="hover:bg-transparent">
            <TableCell colSpan={ACTIVITY_COLUMNS.length}>No records</TableCell>
          </TableRow>
        ) : (
          sortedActivities.map((activity, index) => (
            <TableRow key={`${activity.executed_at}-${index}`} className={ROW_CLASS}>
              <TableCell>{formatDate(activity.executed_at)}</TableCell>
              <TableCell>{activity.method}</TableCell>
              <TableCell>{activity.path}</TableCell>
              <TableCell>{activity.status_code}</TableCell>
              <TableCell>{activity.user_level}</TableCell>
              <TableCell>{errDetailsText(activity)}</TableCell>
            </TableRow>
          ))
        )}
      </TableBody>
    </Table>
  )
}

export function ProfilePage() {
  const navigate = useNavigate()
  const { username = "" } = useParams()
  const payload = getTokenPayload()
  const [activitySince, setActivitySince] = useState(() => toDateTimeLocal(new Date(Date.now() - 7 * DAY_MS)))
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [activeView, setActiveView] = useState<View>("profile")

  useEffect(() => {
    if (activitySince === "") {
      return
    }
    let isActual = true
    getUserProfile(username, new Date(activitySince))
      .then((data) => {
        if (isActual) {
          setProfile(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (isActual) {
          setProfile(null)
          setError(toErrorMessage(err))
        }
      })
    return () => {
      isActual = false
    }
  }, [username, activitySince])

  function handleLogout() {
    clearToken()
    navigate("/login", { replace: true })
  }

  function renderActivitySince(id: string) {
    return (
      <div className="flex flex-col gap-1 rounded-b-md bg-blue-100 py-2">
        <Label htmlFor={id} className="ml-6">
          Activity since:
        </Label>
        <Input
          id={id}
          type="datetime-local"
          className="mr-2 ml-6 w-auto border-purple-300 bg-white"
          value={activitySince}
          onChange={(event) => setActivitySince(event.target.value)}
        />
      </div>
    )
  }

  return (
    <div className="flex h-svh flex-col">
      <header className="flex items-center justify-end gap-4 border border-gray-400 px-4 py-2">
        <span>
          {payload?.username} ({payload?.lvl})
        </span>
        <Button
          variant="outline"
          className="border-gray-400 bg-blue-100"
          onClick={handleLogout}
          aria-label="Log off"
        >
          Log off
        </Button>
      </header>
      <SidebarProvider className="min-h-0 flex-1" style={{ "--sidebar-width": "20%" } as CSSProperties}>
        <aside aria-label="Sidebar" className="w-1/5 border border-gray-400">
          <Sidebar collapsible="none" className="w-full">
            <SidebarHeader>
              <h1 className="px-2 text-lg font-medium">{username}:</h1>
            </SidebarHeader>
            <SidebarContent className="p-2">
              <nav aria-label="Profile sections">
                <SidebarMenu className="gap-1">
                  {VIEWS.map((view) => (
                    <SidebarMenuItem
                      key={view.value}
                      className={activeView === view.value ? "rounded-md border border-black" : undefined}
                    >
                      <SidebarMenuButton
                        className={TAB_CLASS}
                        isActive={activeView === view.value}
                        aria-current={activeView === view.value ? "page" : undefined}
                        onClick={() => setActiveView(view.value)}
                      >
                        {view.label}
                      </SidebarMenuButton>
                      {activeView === view.value &&
                        (view.value === "user-activities" || view.value === "admin-activities") &&
                        renderActivitySince(`${view.value}-since`)}
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              </nav>
            </SidebarContent>
          </Sidebar>
        </aside>
        <main className="min-w-0 flex-1 overflow-auto border border-gray-400 p-4">
          {error && (
            <p role="alert" className="text-destructive">
              {error}
            </p>
          )}
          {profile && activeView === "profile" && (
            <dl className="w-fit">
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">ID</dt>
                <dd className="border-r border-black px-2 py-1">{profile.id}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Username</dt>
                <dd className="border-r border-black px-2 py-1">{profile.username}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Name</dt>
                <dd className="border-r border-black px-2 py-1">{profile.name}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Surname</dt>
                <dd className="border-r border-black px-2 py-1">{profile.surname}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Phone</dt>
                <dd className="border-r border-black px-2 py-1">{profile.phone}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Email</dt>
                <dd className="border-r border-black px-2 py-1">{profile.email}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Level</dt>
                <dd className="border-r border-black px-2 py-1">{profile.lvl}</dd>
              </div>
              <div className={PROFILE_ROW_CLASS}>
                <dt className="border-x border-black px-2 py-1 font-medium">Created at</dt>
                <dd className="border-r border-black px-2 py-1">{formatDate(profile.created_at)}</dd>
              </div>
            </dl>
          )}
          {profile && activeView === "user-activities" && (
            <ActivitiesTable caption="Activity as user" activities={profile.user_activities} />
          )}
          {profile && activeView === "admin-activities" && (
            <ActivitiesTable caption="Activity as admin" activities={profile.admin_activities} />
          )}
          {profile && activeView === "owner-of" && (
            <TasksTable caption="Tasks the user is responsible for" tasks={profile.owner_of} />
          )}
          {profile && activeView === "creator-of" && (
            <TasksTable caption="Tasks the user created" tasks={profile.creator_of} />
          )}
        </main>
      </SidebarProvider>
    </div>
  )
}
