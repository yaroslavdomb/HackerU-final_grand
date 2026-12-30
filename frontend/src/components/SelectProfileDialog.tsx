import { useEffect, useState, type SubmitEvent } from "react"

import { getUsers, type UserLevelInfo } from "@/api/users"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { requestErrorText } from "@/lib/view"

function SelectProfileContent({ onAccept }: { onAccept: (username: string) => void }) {
  const [users, setUsers] = useState<UserLevelInfo[]>([])
  const [username, setUsername] = useState("")
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let isActual = true
    getUsers()
      .then((data) => {
        if (isActual) {
          setUsers(data)
        }
      })
      .catch((err: unknown) => {
        if (isActual) {
          setError(requestErrorText(err, "Failed to load users"))
        }
      })
    return () => {
      isActual = false
    }
  }, [])

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    onAccept(username)
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Select user</DialogTitle>
      </DialogHeader>
      <form id="select-profile-form" className="flex flex-col gap-1" onSubmit={handleSubmit}>
        <Label htmlFor="select-profile-username">Username</Label>
        <select
          id="select-profile-username"
          required
          className="h-8 rounded-lg border border-input bg-white px-2.5 text-sm"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        >
          <option value="" />
          {users.map((user) => (
            <option key={user.id} value={user.username}>
              {user.username}
            </option>
          ))}
        </select>
      </form>
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      <DialogFooter>
        <DialogClose render={<Button variant="outline" />}>Decline</DialogClose>
        <Button type="submit" form="select-profile-form">
          Accept
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

/** Asks whose profile to open; the list of users is loaded every time the window opens. */
export function SelectProfileDialog({
  open,
  onOpenChange,
  onAccept,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onAccept: (username: string) => void
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      {open && <SelectProfileContent onAccept={onAccept} />}
    </Dialog>
  )
}
