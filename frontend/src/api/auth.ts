import { apiClient } from "@/api/client"

export type LoginResponse = {
  token: string
  token_type: string
}

export type RegisterRequest = {
  username: string
  name: string
  surname: string
  phone: string
  email: string
  password: string
}

export async function register(data: RegisterRequest): Promise<void> {
  await apiClient.post("/api/v1/auth/register", data)
}

export async function login(username: string, password: string): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>("/api/v1/auth/login", { username, password })
  return response.data
}
