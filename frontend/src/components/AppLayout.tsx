import { useState, type CSSProperties, type ReactNode } from "react"
import { useLocation, useNavigate } from "react-router"

import { clearToken, getTokenPayload } from "@/auth/token"
import { SelectProfileDialog } from "@/components/SelectProfileDialog"
import { Button } from "@/components/ui/button"
import { Sidebar, SidebarContent, SidebarHeader, SidebarProvider } from "@/components/ui/sidebar"

const NAV_BUTTON_CLASS = "border-gray-400 bg-blue-100"
const NAV_BUTTON_ACTIVE_CLASS = "border-black bg-yellow-200 font-bold hover:bg-yellow-200"

/** Menubar with page buttons and Log off, sidebar on the left, main part with the data. */
export function AppLayout({
  title,
  sidebar,
  children,
}: {
  title?: ReactNode
  sidebar: ReactNode
  children: ReactNode
}) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const payload = getTokenPayload()
  const [isSelectProfileOpen, setIsSelectProfileOpen] = useState(false)

  const pages = [
    { label: "Main", isActive: pathname === "/main", onClick: () => navigate("/main") },
    { label: "Profile", isActive: pathname.startsWith("/users/"), onClick: () => setIsSelectProfileOpen(true) },
    { label: "Tasks", isActive: pathname === "/tasks", onClick: () => navigate("/tasks") },
    { label: "Admin", isActive: pathname === "/admin", onClick: () => navigate("/admin") },
  ]

  function handleProfileAccept(username: string) {
    setIsSelectProfileOpen(false)
    navigate(`/users/${encodeURIComponent(username)}/profile`)
  }

  function handleLogout() {
    clearToken()
    navigate("/login", { replace: true })
  }

  return (
    <div className="flex h-svh flex-col">
      <header className="flex items-center justify-end gap-4 border border-gray-400 px-4 py-2">
        <nav aria-label="Pages" className="mr-auto flex gap-2">
          {pages.map((page) => (
            <Button
              key={page.label}
              variant="outline"
              className={page.isActive ? NAV_BUTTON_ACTIVE_CLASS : NAV_BUTTON_CLASS}
              aria-current={page.isActive ? "page" : undefined}
              onClick={page.onClick}
            >
              {page.label}
            </Button>
          ))}
        </nav>
        <span>
          {payload?.username} ({payload?.lvl})
        </span>
        <Button variant="outline" className={NAV_BUTTON_CLASS} onClick={handleLogout} aria-label="Log off">
          Log off
        </Button>
      </header>
      <SidebarProvider className="min-h-0 flex-1" style={{ "--sidebar-width": "20%" } as CSSProperties}>
        <aside aria-label="Sidebar" className="w-1/5 border border-gray-400">
          <Sidebar collapsible="none" className="w-full">
            {title && (
              <SidebarHeader>
                <h1 className="px-2 text-lg font-medium">{title}</h1>
              </SidebarHeader>
            )}
            <SidebarContent className="p-2">{sidebar}</SidebarContent>
          </Sidebar>
        </aside>
        <main className="min-w-0 flex-1 overflow-auto border border-gray-400 p-4">{children}</main>
      </SidebarProvider>
      <SelectProfileDialog
        open={isSelectProfileOpen}
        onOpenChange={setIsSelectProfileOpen}
        onAccept={handleProfileAccept}
      />
    </div>
  )
}
