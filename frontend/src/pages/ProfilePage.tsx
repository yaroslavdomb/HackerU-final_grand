import { useEffect, useState } from "react"
import axios from "axios"
import { useNavigate, useParams } from "react-router"

import { getUserProfile, type ActionLog, type Task, type UserProfile } from "@/api/users"
import { AppLayout } from "@/components/AppLayout"
import { DateTime } from "@/components/DateTime"
import { SelectProfileDialog } from "@/components/SelectProfileDialog"
import { SortByMenu } from "@/components/SortByMenu"
import { SortableHead } from "@/components/SortableHead"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar"
import {
  ROW_CLASS,
  TAB_CLASS,
  TABLE_HEADER_ROW_CLASS,
  TASK_COLUMNS,
  WIDE_TABLE_CLASS,
  errDetailsText,
  formatDate,
  toDateTimeLocal,
  type TaskColumn,
} from "@/lib/view"
import { getTaskValue, sortRows, toTime, type SortState, type SortValue } from "@/lib/sort"
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

const DAY_MS = 24 * 60 * 60 * 1000

const PROFILE_ROW_CLASS = `grid grid-cols-[8rem_auto] ${ROW_CLASS}`
const VIEWS = [
  { value: "profile", label: "Profile" },
  { value: "user-activities", label: "Activity as user" },
  { value: "admin-activities", label: "Activity as admin" },
  { value: "owner-of", label: "Owner of" },
  { value: "creator-of", label: "Creator of" },
] as const

type View = (typeof VIEWS)[number]["value"]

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

const ACTIVITY_COLUMNS = [
  { key: "executed_at", label: "Executed at" },
  { key: "method", label: "Method" },
  { key: "path", label: "Path" },
  { key: "status_code", label: "Status code" },
  { key: "user_level", label: "User level" },
  { key: "err_details", label: "Error details" },
] as const

type ActivityColumn = (typeof ACTIVITY_COLUMNS)[number]["key"]

const DEFAULT_TASK_SORT: SortState<TaskColumn> = { key: "id", direction: "asc" }
const DEFAULT_ACTIVITY_SORT: SortState<ActivityColumn> = { key: "executed_at", direction: "asc" }

function getActivityValue(activity: ActionLog, key: ActivityColumn): SortValue {
  if (key === "executed_at") {
    return toTime(activity.executed_at)
  }
  if (key === "err_details") {
    return errDetailsText(activity)
  }
  return activity[key]
}

function TasksTable({
  caption,
  tasks,
  sort,
  onSort,
}: {
  caption: string
  tasks: Task[]
  sort: SortState<TaskColumn>
  onSort: (sort: SortState<TaskColumn>) => void
}) {
  const sortedTasks = sortRows(tasks, sort, "id", getTaskValue)
  return (
    <Table className={WIDE_TABLE_CLASS} aria-label={caption}>
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          {TASK_COLUMNS.map((column) => (
            <SortableHead key={column.key} column={column.key} label={column.label} sort={sort} onSort={onSort} />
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
              <TableCell data-label="ID">{task.id}</TableCell>
              <TableCell data-label="Title">{task.title}</TableCell>
              <TableCell data-label="Content">{task.content}</TableCell>
              <TableCell data-label="Status">{task.status}</TableCell>
              <TableCell data-label="Severity">{task.severity}</TableCell>
              <TableCell data-label="Owner">{task.owner}</TableCell>
              <TableCell data-label="Created by">{task.created_by}</TableCell>
              <TableCell data-label="Created at"><DateTime value={task.created_at} /></TableCell>
              <TableCell data-label="Started at"><DateTime value={task.started_at} /></TableCell>
              <TableCell data-label="Finished at"><DateTime value={task.finished_at} /></TableCell>
              <TableCell data-label="Deadline"><DateTime value={task.deadline} /></TableCell>
            </TableRow>
          ))
        )}
      </TableBody>
    </Table>
  )
}

function ActivitiesTable({
  caption,
  activities,
  sort,
  onSort,
}: {
  caption: string
  activities: ActionLog[]
  sort: SortState<ActivityColumn>
  onSort: (sort: SortState<ActivityColumn>) => void
}) {
  const sortedActivities = sortRows(activities, sort, "executed_at", getActivityValue)
  return (
    <Table className={WIDE_TABLE_CLASS} aria-label={caption}>
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          {ACTIVITY_COLUMNS.map((column) => (
            <SortableHead key={column.key} column={column.key} label={column.label} sort={sort} onSort={onSort} />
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
              <TableCell data-label="Executed at">{formatDate(activity.executed_at)}</TableCell>
              <TableCell data-label="Method">{activity.method}</TableCell>
              <TableCell data-label="Path">{activity.path}</TableCell>
              <TableCell data-label="Status code">{activity.status_code}</TableCell>
              <TableCell data-label="User level">{activity.user_level}</TableCell>
              <TableCell data-label="Error details">{errDetailsText(activity)}</TableCell>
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
  const [activitySince, setActivitySince] = useState(() => toDateTimeLocal(new Date(Date.now() - 7 * DAY_MS)))
  const [loadedProfile, setProfile] = useState<UserProfile | null>(null)
  // while another user is loading, the data of the previous one is not shown
  const profile = loadedProfile?.username === username ? loadedProfile : null
  const [error, setError] = useState<string | null>(null)
  const [activeView, setActiveView] = useState<View>("profile")
  const [isSelectProfileOpen, setIsSelectProfileOpen] = useState(false)
  const [taskSort, setTaskSort] = useState(DEFAULT_TASK_SORT)
  const [activitySort, setActivitySort] = useState(DEFAULT_ACTIVITY_SORT)

  // another section or another user starts with the default sorting
  const sectionKey = `${username}/${activeView}`
  const [sortedSectionKey, setSortedSectionKey] = useState(sectionKey)
  if (sortedSectionKey !== sectionKey) {
    setSortedSectionKey(sectionKey)
    setTaskSort(DEFAULT_TASK_SORT)
    setActivitySort(DEFAULT_ACTIVITY_SORT)
  }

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

  function renderActivitySince(id: string) {
    return (
      <div className="flex flex-col gap-1 rounded-b-[calc(var(--radius-md)-1px)] bg-blue-100 py-2">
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
    <AppLayout
      title={`Statistics for: ${username}`}
      sidebar={
        <nav aria-label="Profile sections">
          <SidebarMenu className="gap-1">
            <SidebarMenuItem>
              <SidebarMenuButton className={TAB_CLASS} onClick={() => setIsSelectProfileOpen(true)}>
                Select user
              </SidebarMenuButton>
            </SidebarMenuItem>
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
            {(activeView === "user-activities" || activeView === "admin-activities") && (
              <SortByMenu columns={ACTIVITY_COLUMNS} sort={activitySort} onSort={setActivitySort} />
            )}
            {(activeView === "owner-of" || activeView === "creator-of") && (
              <SortByMenu columns={TASK_COLUMNS} sort={taskSort} onSort={setTaskSort} />
            )}
          </SidebarMenu>
        </nav>
      }
    >
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {profile && activeView === "profile" && (
        <dl className="w-fit">
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">ID</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.id}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Username</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.username}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Name</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.name}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Surname</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.surname}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Phone</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.phone}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Email</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.email}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Level</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{profile.lvl}</dd>
          </div>
          <div className={PROFILE_ROW_CLASS}>
            <dt className="border-x border-black px-2 py-1 font-medium">Created at</dt>
            <dd className="wrap-anywhere border-r border-black px-2 py-1">{formatDate(profile.created_at)}</dd>
          </div>
        </dl>
      )}
      {profile && activeView === "user-activities" && (
        <ActivitiesTable
          caption="Activity as user"
          activities={profile.user_activities}
          sort={activitySort}
          onSort={setActivitySort}
        />
      )}
      {profile && activeView === "admin-activities" && (
        <ActivitiesTable
          caption="Activity as admin"
          activities={profile.admin_activities}
          sort={activitySort}
          onSort={setActivitySort}
        />
      )}
      {profile && activeView === "owner-of" && (
        <TasksTable
          caption="Tasks the user is responsible for"
          tasks={profile.owner_of}
          sort={taskSort}
          onSort={setTaskSort}
        />
      )}
      {profile && activeView === "creator-of" && (
        <TasksTable
          caption="Tasks the user created"
          tasks={profile.creator_of}
          sort={taskSort}
          onSort={setTaskSort}
        />
      )}
      <SelectProfileDialog
        open={isSelectProfileOpen}
        onOpenChange={setIsSelectProfileOpen}
        onAccept={(selected) => {
          setIsSelectProfileOpen(false)
          navigate(`/users/${encodeURIComponent(selected)}/profile`)
        }}
      />
    </AppLayout>
  )
}
