import axios from "axios"

import { clearToken, getToken } from "@/auth/token"

const LOGIN_URL = "/api/v1/auth/login"

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
})

apiClient.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// an expired or fake token: forget it and go to the login page
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (axios.isAxiosError(error) && error.response?.status === 401 && error.config?.url !== LOGIN_URL) {
      clearToken()
      window.location.assign("/login")
    }
    return Promise.reject(error)
  },
)
