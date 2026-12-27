import type { ReactNode } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router"

import { getTokenPayload } from "@/auth/token"
import { LoginPage } from "@/pages/LoginPage"
import { ProfilePage } from "@/pages/ProfilePage"
import { RegisterPage } from "@/pages/RegisterPage"

/** Opens the page only with a valid token, otherwise sends to /login. */
function RequireAuth({ children }: { children: ReactNode }) {
  if (getTokenPayload() === null) {
    return <Navigate to="/login" replace />
  }
  return children
}

/** Sends to the profile of the logged in user, or to /login without a valid token. */
function OwnProfileRedirect() {
  const payload = getTokenPayload()
  if (payload === null) {
    return <Navigate to="/login" replace />
  }
  return <Navigate to={`/users/${encodeURIComponent(payload.username)}/profile`} replace />
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/users/:username/profile"
          element={
            <RequireAuth>
              <ProfilePage />
            </RequireAuth>
          }
        />
        <Route path="*" element={<OwnProfileRedirect />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
