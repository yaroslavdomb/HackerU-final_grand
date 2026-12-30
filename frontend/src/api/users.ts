import { apiClient } from "@/api/client"

// the same as backend/src/core/enums.py
export type UserLevel = "Junior" | "Middle" | "Senior" | "TeamLead" | "Admin"
export type TaskStatus = "opened" | "pending" | "in_progress" | "in_review" | "closed" | "cancelled"

// the same as TaskReadOut in backend/src/schemas/task.py
export type Task = {
  id: number
  title: string | null
  owner: number
  content: string | null
  created_at: string
  created_by: number
  started_at: string | null
  finished_at: string | null
  severity: number
  deadline: string | null
  status: TaskStatus
}

// the same as ActionLogOut in backend/src/schemas/user.py
export type ActionLog = {
  method: string
  path: string
  query_params: Record<string, unknown> | null
  input: Record<string, unknown> | null
  err_details: string | Record<string, unknown>[] | null
  status_code: number
  executed_at: string
  user_name: string
  user_level: UserLevel
  clients_metadata: Record<string, string | null> | null
}

// the same as UserShortInfoOut in backend/src/schemas/user.py
export type UserLevelInfo = {
  id: number
  username: string
  lvl: UserLevel
}

// the same as UserProfileOut in backend/src/schemas/user.py
export type UserProfile = {
  id: number
  username: string
  name: string
  surname: string
  phone: string
  email: string
  created_at: string
  lvl: UserLevel
  owner_of: Task[]
  creator_of: Task[]
  activity_since: string
  user_activities: ActionLog[]
  admin_activities: ActionLog[]
}

export async function getUsers(): Promise<UserLevelInfo[]> {
  const response = await apiClient.get<UserLevelInfo[]>("/api/v1/users")
  return response.data
}

export async function getUserProfile(username: string, activitySince: Date): Promise<UserProfile> {
  const response = await apiClient.get<UserProfile>(`/api/v1/users/${encodeURIComponent(username)}/profile`, {
    params: { activity_since: activitySince.toISOString() },
  })
  return response.data
}
