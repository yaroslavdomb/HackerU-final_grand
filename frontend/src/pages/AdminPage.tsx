import { useEffect, useState, type ReactNode, type SubmitEvent } from "react"

import {
  changeUserLevel,
  checkMongo,
  checkPostgres,
  getCheckupResults,
  startCheckup,
  type DiagnosticCategory,
  type DiagnosticFull,
  type DiagnosticIn,
  type DiagnosticShort,
  type HealthOut,
  type ResponseType,
  type UserLevelUpdateOut,
} from "@/api/admin"
import { getUsers, type UserLevel, type UserLevelInfo } from "@/api/users"
import { AppLayout } from "@/components/AppLayout"
import { DateTime } from "@/components/DateTime"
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
  TAB_CLASS,
  TABLE_CLASS,
  TABLE_HEADER_ROW_CLASS,
  WIDE_TABLE_CLASS,
  requestErrorText,
  toDateTimeLocal,
} from "@/lib/view"

const DAY_MS = 24 * 60 * 60 * 1000
const KEY_VALUE_ROW_CLASS = `grid grid-cols-[10rem_auto] ${ROW_CLASS}`
const SELECT_CLASS = "h-8 rounded-lg border border-input bg-white px-2.5 text-sm"

const VIEWS = [
  { value: "postgres", label: "PostgreSQL DB health" },
  { value: "mongo", label: "Mongo DB health" },
  { value: "change-level", label: "User change level" },
  { value: "checkup-start", label: "Checkup start" },
  { value: "checkup-results", label: "Checkup results" },
] as const

type View = (typeof VIEWS)[number]["value"]

// Admin cannot be assigned, see update_user_level in backend/src/services/admin.py
const ASSIGNABLE_LEVELS: UserLevel[] = ["Junior", "Middle", "Senior", "TeamLead"]
const CATEGORIES: DiagnosticCategory[] = ["Tasks", "Users", "Admin", "All"]
const RESPONSE_TYPES: ResponseType[] = ["Short", "Full"]

function KeyValueList({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="w-fit">
      {rows.map(([key, value]) => (
        <div key={key} className={KEY_VALUE_ROW_CLASS}>
          <dt className="border-x border-black px-2 py-1 font-medium">{key}</dt>
          <dd className="wrap-anywhere border-r border-black px-2 py-1">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function ErrorText({ error }: { error: string | null }) {
  return error ? (
    <p role="alert" className="text-destructive">
      {error}
    </p>
  ) : null
}

/** One row: status, database name and its tables or collections. */
function HealthTable({ health }: { health: HealthOut }) {
  const items = health.tables ?? health.collections ?? []
  return (
    <Table className={TABLE_CLASS} aria-label="Database health">
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          <TableHead>Status</TableHead>
          <TableHead>DB name</TableHead>
          <TableHead>{health.tables ? "Tables" : "Collections"}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        <TableRow className={ROW_CLASS}>
          <TableCell data-label="Status">{health.status}</TableCell>
          <TableCell data-label="DB name">{health.database}</TableCell>
          <TableCell data-label={health.tables ? "Tables" : "Collections"}>{items.join(", ")}</TableCell>
        </TableRow>
      </TableBody>
    </Table>
  )
}

/** The backend does not report the progress, so the bar runs from left to right until the tests are done. */
function RunningTests() {
  return (
    <div className="flex flex-col gap-2">
      <p id="running-tests-title">Running tests</p>
      <div
        role="progressbar"
        aria-labelledby="running-tests-title"
        className="h-3 w-full overflow-hidden rounded-md border border-gray-400 bg-blue-100"
      >
        <div className="h-full w-1/4 animate-progress bg-yellow-200" />
      </div>
    </div>
  )
}

function CheckupDetails({ result }: { result: DiagnosticFull }) {
  return (
    <>
      <Table className={TABLE_CLASS} aria-label="Tests">
        <TableHeader>
          <TableRow className={TABLE_HEADER_ROW_CLASS}>
            <TableHead>Test</TableHead>
            <TableHead>Status</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {result.tests.map((test) => (
            <TableRow key={test.name} className={ROW_CLASS}>
              <TableCell data-label="Test">{test.name}</TableCell>
              <TableCell data-label="Status">{test.status}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <Table className={WIDE_TABLE_CLASS} aria-label="Coverage">
        <TableHeader>
          <TableRow className={TABLE_HEADER_ROW_CLASS}>
            <TableHead>File</TableHead>
            <TableHead>Stmts</TableHead>
            <TableHead>Miss</TableHead>
            <TableHead>Cover, %</TableHead>
            <TableHead>Missing</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {result.coverage.map((file) => (
            <TableRow key={file.file} className={ROW_CLASS}>
              <TableCell data-label="File">{file.file}</TableCell>
              <TableCell data-label="Stmts">{file.stmts}</TableCell>
              <TableCell data-label="Miss">{file.miss}</TableCell>
              <TableCell data-label="Cover, %">{file.cover}</TableCell>
              <TableCell data-label="Missing">{file.missing}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </>
  )
}

function CheckupResultsTable({ results }: { results: DiagnosticShort[] }) {
  return (
    <Table className={WIDE_TABLE_CLASS} aria-label="Checkup results">
      <TableHeader>
        <TableRow className={TABLE_HEADER_ROW_CLASS}>
          <TableHead>ID</TableHead>
          <TableHead>Category</TableHead>
          <TableHead>Executed at</TableHead>
          <TableHead>Duration, sec</TableHead>
          <TableHead>Passed</TableHead>
          <TableHead>Failed</TableHead>
          <TableHead>Errors</TableHead>
          <TableHead>Skipped</TableHead>
          <TableHead>Coverage, %</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {results.length === 0 ? (
          <TableRow className="hover:bg-transparent">
            <TableCell colSpan={9}>No records</TableCell>
          </TableRow>
        ) : (
          results.map((result) => (
            <TableRow key={result.id} className={ROW_CLASS}>
              <TableCell data-label="ID">{result.id}</TableCell>
              <TableCell data-label="Category">{result.category}</TableCell>
              <TableCell data-label="Executed at">
                <DateTime value={result.executed_at} />
              </TableCell>
              <TableCell data-label="Duration, sec">{result.duration_sec}</TableCell>
              <TableCell data-label="Passed">{result.passed}</TableCell>
              <TableCell data-label="Failed">{result.failed}</TableCell>
              <TableCell data-label="Errors">{result.errors}</TableCell>
              <TableCell data-label="Skipped">{result.skipped}</TableCell>
              <TableCell data-label="Coverage, %">{result.coverage_percent}</TableCell>
            </TableRow>
          ))
        )}
      </TableBody>
    </Table>
  )
}

function ChangeLevelContent({
  users,
  loadError,
  onChanged,
}: {
  users: UserLevelInfo[]
  loadError: string | null
  onChanged: (result: UserLevelUpdateOut) => void
}) {
  const [username, setUsername] = useState("")
  const [lvl, setLvl] = useState<UserLevel>("Junior")
  const [reason, setReason] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const currentLevel = users.find((user) => user.username === username)?.lvl ?? ""

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsLoading(true)
    setError(null)
    try {
      onChanged(await changeUserLevel(username, { lvl, reason: reason || null }))
    } catch (err) {
      setError(requestErrorText(err, "Failed to change the user level"))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>User change level</DialogTitle>
      </DialogHeader>
      <form id="change-level-form" className="flex flex-col gap-3" onSubmit={handleSubmit}>
        <div className="flex flex-col gap-1">
          <Label htmlFor="change-level-username">Username</Label>
          <select
            id="change-level-username"
            required
            className={SELECT_CLASS}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          >
            <option value="" />
            {users.map((user) => (
              <option key={user.id} value={user.username}>
                {user.username}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="change-level-current">Current level</Label>
          <Input id="change-level-current" readOnly className="bg-white" value={currentLevel} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="change-level-lvl">New level</Label>
          <select
            id="change-level-lvl"
            className={SELECT_CLASS}
            value={lvl}
            onChange={(event) => setLvl(event.target.value as UserLevel)}
          >
            {ASSIGNABLE_LEVELS.map((level) => (
              <option key={level} value={level}>
                {level}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="change-level-reason">Reason (optional)</Label>
          <Input
            id="change-level-reason"
            className="bg-white"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </div>
      </form>
      <ErrorText error={error ?? loadError} />
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
        <Button type="submit" form="change-level-form" disabled={isLoading}>
          Accept
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

function CheckupStartContent({ onStart }: { onStart: (data: DiagnosticIn) => void }) {
  const [category, setCategory] = useState<DiagnosticCategory>("All")
  const [responseType, setResponseType] = useState<ResponseType>("Short")

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    onStart({ category, response_type: responseType })
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Checkup start</DialogTitle>
      </DialogHeader>
      <form id="checkup-start-form" className="flex flex-col gap-3" onSubmit={handleSubmit}>
        <div className="flex flex-col gap-1">
          <Label htmlFor="checkup-category">Category</Label>
          <select
            id="checkup-category"
            className={SELECT_CLASS}
            value={category}
            onChange={(event) => setCategory(event.target.value as DiagnosticCategory)}
          >
            {CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="checkup-response-type">Response type</Label>
          <select
            id="checkup-response-type"
            className={SELECT_CLASS}
            value={responseType}
            onChange={(event) => setResponseType(event.target.value as ResponseType)}
          >
            {RESPONSE_TYPES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
      </form>
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
        <Button type="submit" form="checkup-start-form">
          Accept
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

export function AdminPage() {
  const [activeView, setActiveView] = useState<View | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [health, setHealth] = useState<HealthOut | null>(null)
  const [users, setUsers] = useState<UserLevelInfo[]>([])
  const [usersError, setUsersError] = useState<string | null>(null)
  const [levelResult, setLevelResult] = useState<UserLevelUpdateOut | null>(null)
  const [checkupResult, setCheckupResult] = useState<DiagnosticShort | DiagnosticFull | null>(null)
  const [checkupError, setCheckupError] = useState<string | null>(null)
  const [isCheckupRunning, setIsCheckupRunning] = useState(false)
  const [results, setResults] = useState<DiagnosticFull[] | null>(null)
  const [resultsSince, setResultsSince] = useState(() =>
    toDateTimeLocal(new Date(Date.now() - 7 * DAY_MS)).slice(0, 10),
  )
  const [isLevelOpen, setIsLevelOpen] = useState(false)
  const [isCheckupOpen, setIsCheckupOpen] = useState(false)

  useEffect(() => {
    if (activeView !== "checkup-results") {
      return
    }
    let isActual = true
    getCheckupResults(resultsSince)
      .then((data) => {
        if (isActual) {
          setResults(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (isActual) {
          setResults(null)
          setError(requestErrorText(err, "Failed to load checkup results"))
        }
      })
    return () => {
      isActual = false
    }
  }, [activeView, resultsSince])

  async function handleHealth(view: "postgres" | "mongo") {
    setHealth(null)
    try {
      setHealth(view === "postgres" ? await checkPostgres() : await checkMongo())
    } catch (err) {
      setError(requestErrorText(err, "Health check failed"))
    }
  }

  async function loadUsers() {
    setUsers([])
    setUsersError(null)
    try {
      setUsers(await getUsers())
    } catch (err) {
      setUsersError(requestErrorText(err, "Failed to load users"))
    }
  }

  async function handleCheckupStart(data: DiagnosticIn) {
    setIsCheckupOpen(false)
    setIsCheckupRunning(true)
    try {
      setCheckupResult(await startCheckup(data))
    } catch (err) {
      setCheckupError(requestErrorText(err, "Failed to execute the checkup"))
    } finally {
      setIsCheckupRunning(false)
    }
  }

  function handleSelect(view: View) {
    setActiveView(view)
    setError(null)
    if (view === "postgres" || view === "mongo") {
      void handleHealth(view)
    } else if (view === "change-level") {
      setLevelResult(null)
      setIsLevelOpen(true)
      void loadUsers()
    } else if (view === "checkup-start" && !isCheckupRunning) {
      setCheckupResult(null)
      setCheckupError(null)
      setIsCheckupOpen(true)
    }
  }

  function renderResultsSince() {
    return (
      <div className="flex flex-col gap-1 rounded-b-[calc(var(--radius-md)-1px)] bg-blue-100 py-2">
        <Label htmlFor="checkup-results-since" className="ml-6">
          Results since:
        </Label>
        <Input
          id="checkup-results-since"
          type="date"
          className="mr-2 ml-6 w-auto border-purple-300 bg-white"
          value={resultsSince}
          onChange={(event) => setResultsSince(event.target.value)}
        />
      </div>
    )
  }

  return (
    <AppLayout
      sidebar={
        <nav aria-label="Admin sections">
          <SidebarMenu className="gap-1">
            {VIEWS.map((view) => (
              <SidebarMenuItem
                key={view.value}
                className={activeView === view.value ? "rounded-md border border-black" : undefined}
              >
                <SidebarMenuButton
                  className={`${TAB_CLASS} bg-blue-100 hover:bg-blue-100 active:bg-blue-100`}
                  isActive={activeView === view.value}
                  aria-current={activeView === view.value ? "page" : undefined}
                  onClick={() => handleSelect(view.value)}
                >
                  {view.label}
                </SidebarMenuButton>
                {activeView === view.value && view.value === "checkup-results" && renderResultsSince()}
              </SidebarMenuItem>
            ))}
          </SidebarMenu>
        </nav>
      }
    >
      <h1 className="sr-only">Admin</h1>
      <ErrorText error={error} />
      {(activeView === "postgres" || activeView === "mongo") && health && <HealthTable health={health} />}
      {activeView === "change-level" && levelResult && (
        <KeyValueList
          rows={[
            ["Username", levelResult.username],
            ["Old level", levelResult.old_lvl],
            ["New level", levelResult.new_lvl],
          ]}
        />
      )}
      {activeView === "checkup-start" && <ErrorText error={checkupError} />}
      {activeView === "checkup-start" && isCheckupRunning && <RunningTests />}
      {activeView === "checkup-start" && checkupResult && (
        <div className="flex flex-col gap-4">
          <CheckupResultsTable results={[checkupResult]} />
          {"tests" in checkupResult && <CheckupDetails result={checkupResult} />}
        </div>
      )}
      {activeView === "checkup-results" && results && <CheckupResultsTable results={results} />}

      <Dialog open={isLevelOpen} onOpenChange={setIsLevelOpen}>
        {isLevelOpen && (
          <ChangeLevelContent
            users={users}
            loadError={usersError}
            onChanged={(result) => {
              setLevelResult(result)
              setIsLevelOpen(false)
            }}
          />
        )}
      </Dialog>
      <Dialog open={isCheckupOpen} onOpenChange={setIsCheckupOpen}>
        {isCheckupOpen && (
          <CheckupStartContent onStart={(data) => void handleCheckupStart(data)} />
        )}
      </Dialog>
    </AppLayout>
  )
}
