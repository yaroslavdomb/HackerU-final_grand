import type { ReactNode } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router"

import { getTokenPayload } from "@/auth/token"
import { HomePage } from "@/pages/HomePage"
import { LoginPage } from "@/pages/LoginPage"

/** Opens the page only with a valid token, otherwise sends to /login. */
function RequireAuth({ children }: { children: ReactNode }) {
  if (getTokenPayload() === null) {
    return <Navigate to="/login" replace />
  }
  return children
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <RequireAuth>
              <HomePage />
            </RequireAuth>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
