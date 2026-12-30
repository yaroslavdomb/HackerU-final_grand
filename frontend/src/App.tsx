import type { ReactNode } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router"

import { getTokenPayload } from "@/auth/token"
import { AdminPage } from "@/pages/AdminPage"
import { LoginPage } from "@/pages/LoginPage"
import { MainPage } from "@/pages/MainPage"
import { ProfilePage } from "@/pages/ProfilePage"
import { RegisterPage } from "@/pages/RegisterPage"
import { TasksPage } from "@/pages/TasksPage"

/** Opens the page only with a valid token, otherwise sends to /login. */
function RequireAuth({ children }: { children: ReactNode }) {
  if (getTokenPayload() === null) {
    return <Navigate to="/login" replace />
  }
  return children
}

/** Sends to the main page, or to /login without a valid token. */
function MainRedirect() {
  if (getTokenPayload() === null) {
    return <Navigate to="/login" replace />
  }
  return <Navigate to="/main" replace />
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/main"
          element={
            <RequireAuth>
              <MainPage />
            </RequireAuth>
          }
        />
        <Route
          path="/tasks"
          element={
            <RequireAuth>
              <TasksPage />
            </RequireAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireAuth>
              <AdminPage />
            </RequireAuth>
          }
        />
        <Route
          path="/users/:username/profile"
          element={
            <RequireAuth>
              <ProfilePage />
            </RequireAuth>
          }
        />
        <Route path="*" element={<MainRedirect />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
