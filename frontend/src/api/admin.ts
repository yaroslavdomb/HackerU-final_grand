import { apiClient } from "@/api/client"
import type { UserLevel } from "@/api/users"

const ADMIN_URL = "/api/v1/admin"

// the same as check_postgres_health / check_mongo_health in backend/src/services/admin.py
export type HealthOut = {
  status: string
  database: string
  tables?: string[]
  collections?: string[]
}

// the same as UserLevelUpdateIn / UserLevelUpdateOut in backend/src/schemas/user.py
export type UserLevelUpdateIn = {
  lvl: UserLevel
  reason: string | null
}

export type UserLevelUpdateOut = {
  username: string
  old_lvl: UserLevel
  new_lvl: UserLevel
}

// the same as backend/src/schemas/diagnostic.py
export type DiagnosticCategory = "Tasks" | "Users" | "Admin" | "All"
export type ResponseType = "Short" | "Full"

export type DiagnosticIn = {
  category: DiagnosticCategory
  response_type: ResponseType
}

export type CaseResult = {
  name: string
  status: "passed" | "failed" | "error" | "skipped"
}

export type FileCoverage = {
  file: string
  stmts: number
  miss: number
  cover: number
  missing: string
}

export type DiagnosticShort = {
  id: string
  category: DiagnosticCategory
  executed_at: string
  duration_sec: number
  passed: number
  failed: number
  errors: number
  skipped: number
  coverage_percent: number
}

export type DiagnosticFull = DiagnosticShort & {
  tests: CaseResult[]
  coverage: FileCoverage[]
}

export async function checkPostgres(): Promise<HealthOut> {
  const response = await apiClient.get<HealthOut>(`${ADMIN_URL}/health/postgres`)
  return response.data
}

export async function checkMongo(): Promise<HealthOut> {
  const response = await apiClient.get<HealthOut>(`${ADMIN_URL}/health/mongo`)
  return response.data
}

export async function changeUserLevel(username: string, data: UserLevelUpdateIn): Promise<UserLevelUpdateOut> {
  const response = await apiClient.patch<UserLevelUpdateOut>(
    `${ADMIN_URL}/level/${encodeURIComponent(username)}`,
    data,
  )
  return response.data
}

export async function startCheckup(data: DiagnosticIn): Promise<DiagnosticShort | DiagnosticFull> {
  const response = await apiClient.post<DiagnosticShort | DiagnosticFull>(`${ADMIN_URL}/checkup`, data)
  return response.data
}

/** Results since the date (YYYY-MM-DD), all results when the date is empty. */
export async function getCheckupResults(from: string): Promise<DiagnosticFull[]> {
  const response = await apiClient.get<DiagnosticFull[]>(`${ADMIN_URL}/checkup`, {
    params: from ? { from } : {},
  })
  return response.data
}
