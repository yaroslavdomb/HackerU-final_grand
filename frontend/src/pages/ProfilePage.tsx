import { useEffect, useState, type CSSProperties } from "react"
import axios from "axios"
import { useNavigate, useParams } from "react-router"

import { getUserProfile, type ActionLog, type Task, type UserProfile } from "@/api/users"
import { clearToken, getTokenPayload } from "@/auth/token"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Sidebar, SidebarContent, SidebarProvider } from "@/components/ui/sidebar"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

const DAY_MS = 24 * 60 * 60 * 1000

const TABLE_CLASS = "[&_td]:border-x [&_td]:border-x-black [&_th]:border-x [&_th]:border-x-black"
const TABLE_HEADER_ROW_CLASS = "bg-yellow-100 hover:bg-yellow-100 [&_th]:text-black"
const ROW_CLASS = "hover:bg-transparent even:bg-blue-100 even:hover:bg-blue-100"
const PROFILE_ROW_CLASS = `grid grid-cols-[8rem_auto] ${ROW_CLASS}`
const TAB_CLASS =
  "rounded-md border-gray-200 text-gray-400 data-active:bg-yellow-200 data-active:font-bold data-active:text-black"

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

function TasksTable({ caption, tasks }: { caption: string; tasks: Task[] }) {
  return (
    <Table className={TABLE_CLASS} aria-label={caption}>
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          <TableHead>ID</TableHead>
          <TableHead>Title</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Severity</TableHead>
          <TableHead>Owner</TableHead>
          <TableHead>Created by</TableHead>
          <TableHead>Created at</TableHead>
          <TableHead>Started at</TableHead>
          <TableHead>Finished at</TableHead>
          <TableHead>Deadline</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {tasks.length === 0 ? (
          <TableRow className="hover:bg-transparent">
            <TableCell colSpan={10}>No records</TableCell>
          </TableRow>
        ) : (
          tasks.map((task) => (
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
  return (
    <Table className={TABLE_CLASS} aria-label={caption}>
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          <TableHead>Executed at</TableHead>
          <TableHead>Method</TableHead>
          <TableHead>Path</TableHead>
          <TableHead>Status code</TableHead>
          <TableHead>User level</TableHead>
          <TableHead>Error details</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {activities.length === 0 ? (
          <TableRow className="hover:bg-transparent">
            <TableCell colSpan={6}>No records</TableCell>
          </TableRow>
        ) : (
          activities.map((activity, index) => (
            <TableRow key={`${activity.executed_at}-${index}`} className={ROW_CLASS}>
              <TableCell>{formatDate(activity.executed_at)}</TableCell>
              <TableCell>{activity.method}</TableCell>
              <TableCell>{activity.path}</TableCell>
              <TableCell>{activity.status_code}</TableCell>
              <TableCell>{activity.user_level}</TableCell>
              <TableCell>
                {typeof activity.err_details === "string"
                  ? activity.err_details
                  : activity.err_details && JSON.stringify(activity.err_details)}
              </TableCell>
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
      <div className="flex items-center gap-2">
        <Label htmlFor={id}>Activity since</Label>
        <Input
          id={id}
          type="datetime-local"
          className="w-auto bg-white"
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
            <SidebarContent className="p-4">Sidebar</SidebarContent>
          </Sidebar>
        </aside>
        <main className="min-w-0 flex-1 overflow-auto border border-gray-400 p-4">
          <h1 className="mb-4 text-lg font-medium">{username}:</h1>
          {error && (
            <p role="alert" className="text-destructive">
              {error}
            </p>
          )}
          {profile && (
            <Tabs defaultValue="profile">
              <TabsList>
                <TabsTrigger className={TAB_CLASS} value="profile">Profile</TabsTrigger>
                <TabsTrigger className={TAB_CLASS} value="user-activities">Activity as user</TabsTrigger>
                <TabsTrigger className={TAB_CLASS} value="admin-activities">Activity as admin</TabsTrigger>
                <TabsTrigger className={TAB_CLASS} value="owner-of">Owner of</TabsTrigger>
                <TabsTrigger className={TAB_CLASS} value="creator-of">Creator of</TabsTrigger>
              </TabsList>
              <TabsContent value="profile">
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
              </TabsContent>
              <TabsContent value="user-activities" className="flex flex-col gap-4">
                {renderActivitySince("user-activity-since")}
                <ActivitiesTable caption="Activity as user" activities={profile.user_activities} />
              </TabsContent>
              <TabsContent value="admin-activities" className="flex flex-col gap-4">
                {renderActivitySince("admin-activity-since")}
                <ActivitiesTable caption="Activity as admin" activities={profile.admin_activities} />
              </TabsContent>
              <TabsContent value="owner-of">
                <TasksTable caption="Tasks the user is responsible for" tasks={profile.owner_of} />
              </TabsContent>
              <TabsContent value="creator-of">
                <TasksTable caption="Tasks the user created" tasks={profile.creator_of} />
              </TabsContent>
            </Tabs>
          )}
        </main>
      </SidebarProvider>
    </div>
  )
}
