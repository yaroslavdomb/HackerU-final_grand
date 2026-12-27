import { apiClient } from "@/api/client"
import type { ActionLog, Task, TaskStatus } from "@/api/users"

const TASKS_URL = "/api/v1/tasks"
export const TASKS_PAGE_SIZE = 25
const EXPORT_FILE_NAME = "tasks.csv"

// the same as PageInfo in backend/src/schemas/page.py
export type PageInfo = {
  has_more: boolean
  has_prev: boolean
  page_size: number
  curr_page: number
  total_records: number
  total_pages: number
}

// the same as TasksReadOut in backend/src/schemas/task.py
export type TasksPage = {
  tasks: Task[]
  page_info: PageInfo
}

// the same as TaskCreateIn in backend/src/schemas/task.py
export type TaskCreateIn = {
  title: string
  owner: number
  content: string
  severity: number
  deadline: string | null
  status: TaskStatus
}

// the same as TaskChangeIn in backend/src/schemas/task.py
export type TaskChangeIn = Partial<{
  title: string
  owner: number
  content: string
  started_at: string
  finished_at: string
  severity: number
  deadline: string
  status: TaskStatus
}>

export async function getTasks(offset: number): Promise<TasksPage> {
  const response = await apiClient.get<TasksPage>(`${TASKS_URL}/`, {
    params: { limit: TASKS_PAGE_SIZE, offset },
  })
  return response.data
}

export async function getTask(id: number): Promise<Task> {
  const response = await apiClient.get<Task>(`${TASKS_URL}/${id}`)
  return response.data
}

export async function createTask(data: TaskCreateIn): Promise<void> {
  await apiClient.post(`${TASKS_URL}/`, data)
}

export async function changeTask(id: number, data: TaskChangeIn): Promise<void> {
  await apiClient.patch(`${TASKS_URL}/${id}`, data)
}

export async function deleteTask(id: number): Promise<void> {
  await apiClient.delete(`${TASKS_URL}/${id}`)
}

export async function getTaskChanges(id: number): Promise<ActionLog[]> {
  const response = await apiClient.get<ActionLog[]>(`${TASKS_URL}/${id}/changes`)
  return response.data
}

export async function importTasks(file: File): Promise<void> {
  const formData = new FormData()
  formData.append("file", file)
  await apiClient.post(`${TASKS_URL}/import`, formData)
}

/** Downloads all tasks as a CSV file. */
export async function exportTasks(): Promise<void> {
  const response = await apiClient.get<Blob>(`${TASKS_URL}/export`, { responseType: "blob" })
  const url = URL.createObjectURL(response.data)
  const link = document.createElement("a")
  link.href = url
  link.download = EXPORT_FILE_NAME
  link.click()
  URL.revokeObjectURL(url)
}
