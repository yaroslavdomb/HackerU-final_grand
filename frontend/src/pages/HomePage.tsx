import { useNavigate } from "react-router"

import { clearToken, getTokenPayload } from "@/auth/token"
import { Button } from "@/components/ui/button"

export function HomePage() {
  const navigate = useNavigate()
  const payload = getTokenPayload()

  function handleLogout() {
    clearToken()
    navigate("/login", { replace: true })
  }

  return (
    <div className="flex min-h-svh flex-col items-center justify-center gap-4">
      <p>
        You are logged in as {payload?.username} ({payload?.lvl})
      </p>
      <Button variant="outline" onClick={handleLogout}>
        Log off
      </Button>
    </div>
  )
}
