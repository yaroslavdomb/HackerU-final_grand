import { apiClient } from "@/api/client"

export type LoginResponse = {
  token: string
  token_type: string
}

export async function login(username: string, password: string): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>("/api/v1/auth/login", { username, password })
  return response.data
}
