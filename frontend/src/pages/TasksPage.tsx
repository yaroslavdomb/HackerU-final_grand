import { useEffect, useRef, useState, type ChangeEvent, type SubmitEvent } from "react"
import { PenLine, ScrollText, Trash2 } from "lucide-react"

import {
  changeTask,
  createTask,
  deleteTask,
  exportTasks,
  getTask,
  getTaskChanges,
  getTasks,
  importTasks,
  type TaskChangeIn,
} from "@/api/tasks"
import { getUsers, type ActionLog, type Task, type TaskStatus } from "@/api/users"
import { AppLayout } from "@/components/AppLayout"
import { DateTime } from "@/components/DateTime"
import { SortByMenu } from "@/components/SortByMenu"
import { SortableHead } from "@/components/SortableHead"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import {
  ROW_CLASS,
  TABLE_CLASS,
  TABLE_HEADER_ROW_CLASS,
  TASK_COLUMNS,
  WIDE_TABLE_CLASS,
  errDetailsText,
  formatDate,
  requestErrorText,
  toDateTimeLocal,
  type TaskColumn,
} from "@/lib/view"
import { getTaskValue, sortRows, type SortState } from "@/lib/sort"

const SIDEBAR_BUTTON_CLASS = "rounded-md border border-gray-400 bg-blue-100"
const FIELD_CLASS = "bg-white"
const SELECT_CLASS = "h-8 rounded-lg border border-input bg-white px-2.5 text-sm"
const DIALOG_WIDE_CLASS = "sm:max-w-4xl"
const DIALOG_FORM_CLASS = "max-h-[90svh] overflow-y-auto"

// the same as TaskStatus in backend/src/core/enums.py
const STATUSES: TaskStatus[] = ["opened", "pending", "in_progress", "in_review", "closed", "cancelled"]

type TaskForm = {
  title: string
  owner: string
  content: string
  severity: string
  status: TaskStatus
  deadline: string
  started_at: string
  finished_at: string
}

const EMPTY_FORM: TaskForm = {
  title: "",
  owner: "",
  content: "",
  severity: "0",
  status: "pending",
  deadline: "",
  started_at: "",
  finished_at: "",
}

function toFormDate(value: string | null): string {
  return value ? toDateTimeLocal(new Date(value), true) : ""
}

function toIsoDate(value: string): string {
  return new Date(value).toISOString()
}

function taskToForm(task: Task): TaskForm {
  return {
    title: task.title ?? "",
    owner: String(task.owner),
    content: task.content ?? "",
    severity: String(task.severity),
    status: task.status,
    deadline: toFormDate(task.deadline),
    started_at: toFormDate(task.started_at),
    finished_at: toFormDate(task.finished_at),
  }
}

/** Only the fields that differ from the current state of the task. */
function formChanges(initial: TaskForm, form: TaskForm): TaskChangeIn {
  const changes: TaskChangeIn = {}
  if (form.title !== initial.title) changes.title = form.title
  if (form.owner !== initial.owner) changes.owner = Number(form.owner)
  if (form.content !== initial.content) changes.content = form.content
  if (form.severity !== initial.severity) changes.severity = Number(form.severity)
  if (form.status !== initial.status) changes.status = form.status
  if (form.deadline !== initial.deadline && form.deadline) changes.deadline = toIsoDate(form.deadline)
  if (form.started_at !== initial.started_at && form.started_at) changes.started_at = toIsoDate(form.started_at)
  if (form.finished_at !== initial.finished_at && form.finished_at) changes.finished_at = toIsoDate(form.finished_at)
  return changes
}

function ErrorText({ error }: { error: string | null }) {
  return error ? (
    <p role="alert" className="text-destructive">
      {error}
    </p>
  ) : null
}

function TaskFields({
  idPrefix,
  form,
  onChange,
  withProgress,
  ownerIds,
}: {
  idPrefix: string
  form: TaskForm
  onChange: (form: TaskForm) => void
  withProgress: boolean
  /** Existing user IDs: the owner is selected from this list; without it the ID is typed in. */
  ownerIds?: number[]
}) {
  function handleChange(event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) {
    onChange({ ...form, [event.target.name]: event.target.value })
  }
  function renderDate(name: "deadline" | "started_at" | "finished_at", label: string) {
    return (
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${idPrefix}-${name}`}>{label}</Label>
        <Input
          id={`${idPrefix}-${name}`}
          name={name}
          type="datetime-local"
          step={1}
          className={FIELD_CLASS}
          value={form[name]}
          onChange={handleChange}
        />
      </div>
    )
  }
  return (
    <>
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${idPrefix}-title`}>Title</Label>
        <Input
          id={`${idPrefix}-title`}
          name="title"
          maxLength={40}
          className={FIELD_CLASS}
          value={form.title}
          onChange={handleChange}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${idPrefix}-owner`}>Owner (user ID)</Label>
        {ownerIds ? (
          <select
            id={`${idPrefix}-owner`}
            name="owner"
            required
            className={SELECT_CLASS}
            value={form.owner}
            onChange={handleChange}
          >
            <option value="" />
            {ownerIds.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        ) : (
          <Input
            id={`${idPrefix}-owner`}
            name="owner"
            type="number"
            min={1}
            required
            className={FIELD_CLASS}
            value={form.owner}
            onChange={handleChange}
          />
        )}
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${idPrefix}-content`}>Content</Label>
        <textarea
          id={`${idPrefix}-content`}
          name="content"
          required
          rows={3}
          className="rounded-lg border border-input bg-white px-2.5 py-1 text-sm"
          value={form.content}
          onChange={handleChange}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${idPrefix}-severity`}>Severity (0–9)</Label>
        <Input
          id={`${idPrefix}-severity`}
          name="severity"
          type="number"
          min={0}
          max={9}
          required
          className={FIELD_CLASS}
          value={form.severity}
          onChange={handleChange}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${idPrefix}-status`}>Status</Label>
        <select
          id={`${idPrefix}-status`}
          name="status"
          className={SELECT_CLASS}
          value={form.status}
          onChange={handleChange}
        >
          {STATUSES.map((status) => (
            <option key={status} value={status}>
              {status}
            </option>
          ))}
        </select>
      </div>
      {renderDate("deadline", "Deadline")}
      {withProgress && renderDate("started_at", "Started at")}
      {withProgress && renderDate("finished_at", "Finished at")}
    </>
  )
}

function EditTaskContent({ task, onSaved }: { task: Task; onSaved: (task: Task) => void }) {
  const [initial] = useState(() => taskToForm(task))
  const [form, setForm] = useState(initial)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const changes = formChanges(initial, form)
    if (Object.keys(changes).length === 0) {
      onSaved(task)
      return
    }
    setIsLoading(true)
    setError(null)
    try {
      await changeTask(task.id, changes)
      onSaved(await getTask(task.id))
    } catch (err) {
      setError(requestErrorText(err, "Failed to change the task"))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <DialogContent className={DIALOG_FORM_CLASS}>
      <DialogHeader>
        <DialogTitle>Edit task {task.id}</DialogTitle>
      </DialogHeader>
      <form id="edit-task-form" className="flex flex-col gap-3" onSubmit={handleSubmit}>
        <TaskFields idPrefix="edit" form={form} onChange={setForm} withProgress />
      </form>
      <ErrorText error={error} />
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Discard</DialogClose>
        <Button type="submit" form="edit-task-form" disabled={isLoading}>
          Accept
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

function CreateTaskContent({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [ownerIds, setOwnerIds] = useState<number[]>([])
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  useEffect(() => {
    let isActual = true
    getUsers()
      .then((users) => {
        if (isActual) {
          setOwnerIds(users.map((user) => user.id).sort((a, b) => a - b))
        }
      })
      .catch((err: unknown) => {
        if (isActual) {
          setError(requestErrorText(err, "Failed to load users"))
        }
      })
    return () => {
      isActual = false
    }
  }, [])

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsLoading(true)
    setError(null)
    try {
      await createTask({
        title: form.title,
        owner: Number(form.owner),
        content: form.content,
        severity: Number(form.severity),
        status: form.status,
        deadline: form.deadline ? toIsoDate(form.deadline) : null,
      })
      onCreated()
    } catch (err) {
      setError(requestErrorText(err, "Failed to create the task"))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <DialogContent className={DIALOG_FORM_CLASS}>
      <DialogHeader>
        <DialogTitle>New task</DialogTitle>
      </DialogHeader>
      <form id="create-task-form" className="flex flex-col gap-3" onSubmit={handleSubmit}>
        <TaskFields idPrefix="create" form={form} onChange={setForm} withProgress={false} ownerIds={ownerIds} />
      </form>
      <ErrorText error={error} />
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Discard</DialogClose>
        <Button type="submit" form="create-task-form" disabled={isLoading}>
          Accept
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

function DeleteTaskContent({ task, onDeleted }: { task: Task; onDeleted: (id: number) => void }) {
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  async function handleDelete() {
    setIsLoading(true)
    setError(null)
    try {
      await deleteTask(task.id)
      onDeleted(task.id)
    } catch (err) {
      setError(requestErrorText(err, "Failed to delete the task"))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Delete task {task.id}</DialogTitle>
      </DialogHeader>
      <p>Are you sure you want to delete this task?</p>
      <ErrorText error={error} />
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>No</DialogClose>
        <Button onClick={() => void handleDelete()} disabled={isLoading}>
          Yes
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

function HistoryFilterContent({ task, onLoaded }: { task: Task; onLoaded: (changes: ActionLog[]) => void }) {
  const [from, setFrom] = useState("")
  const [till, setTill] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsLoading(true)
    setError(null)
    try {
      const changes = await getTaskChanges(task.id)
      const fromTime = from ? Date.parse(from) : -Infinity
      const tillTime = till ? Date.parse(till) : Infinity
      onLoaded(
        changes.filter((change) => {
          const time = Date.parse(change.executed_at)
          return time >= fromTime && time <= tillTime
        }),
      )
    } catch (err) {
      setError(requestErrorText(err, "Failed to load the task changes"))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Changes of task {task.id}</DialogTitle>
      </DialogHeader>
      <form id="history-form" className="flex flex-col gap-3" onSubmit={handleSubmit}>
        <div className="flex flex-col gap-1">
          <Label htmlFor="history-from">From</Label>
          <Input
            id="history-from"
            type="datetime-local"
            step={1}
            className={FIELD_CLASS}
            value={from}
            onChange={(event) => setFrom(event.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="history-till">Till</Label>
          <Input
            id="history-till"
            type="datetime-local"
            step={1}
            className={FIELD_CLASS}
            value={till}
            onChange={(event) => setTill(event.target.value)}
          />
        </div>
      </form>
      <ErrorText error={error} />
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Discard</DialogClose>
        <Button type="submit" form="history-form" disabled={isLoading}>
          Accept
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

function ChangesContent({ task, changes }: { task: Task; changes: ActionLog[] }) {
  return (
    <DialogContent className={DIALOG_WIDE_CLASS}>
      <DialogHeader>
        <DialogTitle>Changes of task {task.id}</DialogTitle>
      </DialogHeader>
      <div className="max-h-[60svh] overflow-auto">
        <Table className={TABLE_CLASS} aria-label={`Changes of task ${task.id}`}>
          <TableHeader>
            <TableRow className={TABLE_HEADER_ROW_CLASS}>
              <TableHead>Executed at</TableHead>
              <TableHead>User</TableHead>
              <TableHead>Input</TableHead>
              <TableHead>Status code</TableHead>
              <TableHead>Error details</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {changes.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5}>No records</TableCell>
              </TableRow>
            ) : (
              changes.map((change, index) => (
                <TableRow key={`${change.executed_at}-${index}`} className={ROW_CLASS}>
                  <TableCell data-label="Executed at">{formatDate(change.executed_at)}</TableCell>
                  <TableCell data-label="User">{change.user_name}</TableCell>
                  <TableCell data-label="Input" className="whitespace-normal">{change.input ? JSON.stringify(change.input) : ""}</TableCell>
                  <TableCell data-label="Status code">{change.status_code}</TableCell>
                  <TableCell data-label="Error details" className="whitespace-normal">{errDetailsText(change)}</TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Close</DialogClose>
      </DialogFooter>
    </DialogContent>
  )
}

export function TasksPage() {
  const [tasks, setTasks] = useState<Task[]>([])
  const [hasMore, setHasMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [reloadCount, setReloadCount] = useState(0)
  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [editingTask, setEditingTask] = useState<Task | null>(null)
  const [deletingTask, setDeletingTask] = useState<Task | null>(null)
  const [historyTask, setHistoryTask] = useState<Task | null>(null)
  const [changes, setChanges] = useState<{ task: Task; changes: ActionLog[] } | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [sort, setSort] = useState<SortState<TaskColumn>>({ key: "id", direction: "asc" })
  const sortedTasks = sortRows(tasks, sort, "id", getTaskValue)

  useEffect(() => {
    let isActual = true
    getTasks(0)
      .then((page) => {
        if (isActual) {
          setTasks(page.tasks)
          setHasMore(page.page_info.has_more)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (isActual) {
          setError(requestErrorText(err, "Failed to load tasks"))
        }
      })
    return () => {
      isActual = false
    }
  }, [reloadCount])

  async function handleLoadMore() {
    setIsLoading(true)
    try {
      const page = await getTasks(tasks.length)
      setTasks([...tasks, ...page.tasks])
      setHasMore(page.page_info.has_more)
      setError(null)
    } catch (err) {
      setError(requestErrorText(err, "Failed to load tasks"))
    } finally {
      setIsLoading(false)
    }
  }

  async function handleImport(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ""
    if (!file) {
      return
    }
    try {
      await importTasks(file)
      setReloadCount((count) => count + 1)
    } catch (err) {
      setError(requestErrorText(err, "Failed to import tasks"))
    }
  }

  async function handleExport() {
    try {
      await exportTasks()
    } catch (err) {
      setError(requestErrorText(err, "Failed to export tasks"))
    }
  }

  return (
    <AppLayout
      sidebar={
        <SidebarMenu className="gap-1">
          <SidebarMenuItem>
            <SidebarMenuButton className={SIDEBAR_BUTTON_CLASS} onClick={() => setIsCreateOpen(true)}>
              Add new
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <SidebarMenuButton className={SIDEBAR_BUTTON_CLASS} onClick={() => fileInputRef.current?.click()}>
              Import
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <SidebarMenuButton className={SIDEBAR_BUTTON_CLASS} onClick={() => void handleExport()}>
              Export
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SortByMenu columns={TASK_COLUMNS} sort={sort} onSort={setSort} />
        </SidebarMenu>
      }
    >
      <h1 className="sr-only">Tasks</h1>
      <input
        ref={fileInputRef}
        type="file"
        accept=".csv"
        className="hidden"
        aria-label="CSV file to import"
        onChange={(event) => void handleImport(event)}
      />
      <ErrorText error={error} />
      <Table className={WIDE_TABLE_CLASS} aria-label="Tasks">
        <TableHeader>
          <TableRow className={TABLE_HEADER_ROW_CLASS}>
            {TASK_COLUMNS.map((column) => (
              <SortableHead key={column.key} column={column.key} label={column.label} sort={sort} onSort={setSort} />
            ))}
            <TableHead>Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {sortedTasks.length === 0 ? (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={TASK_COLUMNS.length + 1}>No records</TableCell>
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
                <TableCell data-label="Actions" className="px-1">
                  <div className="flex">
                    <Button
                      variant="ghost"
                      size="icon-xs"
                      className="w-4 max-lg:size-8"
                      aria-label={`Delete task ${task.id}`}
                      onClick={() => setDeletingTask(task)}
                    >
                      <Trash2 />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-xs"
                      className="w-4 max-lg:size-8"
                      aria-label={`Edit task ${task.id}`}
                      onClick={() => setEditingTask(task)}
                    >
                      <PenLine />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-xs"
                      className="w-4 max-lg:size-8"
                      aria-label={`Changes of task ${task.id}`}
                      onClick={() => setHistoryTask(task)}
                    >
                      <ScrollText />
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
      {hasMore && (
        <Button
          variant="outline"
          className="mt-4 border-gray-400 bg-blue-100"
          onClick={() => void handleLoadMore()}
          disabled={isLoading}
        >
          Load more
        </Button>
      )}

      <Dialog open={isCreateOpen} onOpenChange={setIsCreateOpen}>
        {isCreateOpen && (
          <CreateTaskContent
            onCreated={() => {
              setIsCreateOpen(false)
              setReloadCount((count) => count + 1)
            }}
          />
        )}
      </Dialog>
      <Dialog open={editingTask !== null} onOpenChange={(open) => !open && setEditingTask(null)}>
        {editingTask && (
          <EditTaskContent
            key={editingTask.id}
            task={editingTask}
            onSaved={(saved) => {
              setTasks(tasks.map((task) => (task.id === saved.id ? saved : task)))
              setEditingTask(null)
            }}
          />
        )}
      </Dialog>
      <Dialog open={deletingTask !== null} onOpenChange={(open) => !open && setDeletingTask(null)}>
        {deletingTask && (
          <DeleteTaskContent
            key={deletingTask.id}
            task={deletingTask}
            onDeleted={(id) => {
              setTasks(tasks.filter((task) => task.id !== id))
              setDeletingTask(null)
            }}
          />
        )}
      </Dialog>
      <Dialog open={historyTask !== null} onOpenChange={(open) => !open && setHistoryTask(null)}>
        {historyTask && (
          <HistoryFilterContent
            key={historyTask.id}
            task={historyTask}
            onLoaded={(loaded) => {
              setChanges({ task: historyTask, changes: loaded })
              setHistoryTask(null)
            }}
          />
        )}
      </Dialog>
      <Dialog open={changes !== null} onOpenChange={(open) => !open && setChanges(null)}>
        {changes && <ChangesContent task={changes.task} changes={changes.changes} />}
      </Dialog>
    </AppLayout>
  )
}
