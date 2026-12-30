import { useState, type MouseEvent, type ReactNode } from "react"
import { useLocation, useNavigate } from "react-router"

import { clearToken, getTokenPayload } from "@/auth/token"
import { SelectProfileDialog } from "@/components/SelectProfileDialog"
import { Button } from "@/components/ui/button"
import {
  Sidebar,
  SidebarContent,
  SidebarHeader,
  SidebarProvider,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar"
import { useIsMobile } from "@/hooks/use-mobile"

const NAV_BUTTON_CLASS = "border-gray-400 bg-blue-100"
const NAV_BUTTON_ACTIVE_CLASS = "border-black bg-yellow-200 font-bold hover:bg-yellow-200"

/** Sliding panel for phones; a click on any button inside closes it, except the ones that open a dropdown. */
function MobileSidebar({ children }: { children: ReactNode }) {
  const { setOpenMobile } = useSidebar()

  function handleClick(event: MouseEvent<HTMLDivElement>) {
    const button = (event.target as Element).closest("button")
    if (button && button.getAttribute("aria-haspopup") !== "menu") {
      setOpenMobile(false)
    }
  }

  return (
    <Sidebar>
      <div className="flex min-h-0 flex-1 flex-col" onClick={handleClick}>
        {children}
      </div>
    </Sidebar>
  )
}

/** Menubar with page buttons and Log off, sidebar on the left, main part with the data. On phones the page buttons and the sidebar are in a sliding panel. */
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
  const isMobile = useIsMobile()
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

  const pageButtons = pages.map((page) => (
    <Button
      key={page.label}
      variant="outline"
      className={page.isActive ? NAV_BUTTON_ACTIVE_CLASS : NAV_BUTTON_CLASS}
      aria-current={page.isActive ? "page" : undefined}
      onClick={page.onClick}
    >
      {page.label}
    </Button>
  ))

  const sidebarContent = (
    <>
      {title && (
        <SidebarHeader>
          <h1 className="px-2 text-lg font-medium">{title}</h1>
        </SidebarHeader>
      )}
      <SidebarContent className="p-2">{sidebar}</SidebarContent>
    </>
  )

  return (
    <SidebarProvider className="h-svh min-h-0 flex-col">
      <header className="flex shrink-0 items-center justify-end gap-4 border border-gray-400 px-4 py-2">
        {isMobile ? (
          <SidebarTrigger className="mr-auto" />
        ) : (
          <nav aria-label="Pages" className="mr-auto flex gap-2 max-md:hidden">
            {pageButtons}
          </nav>
        )}
        <span className="min-w-0 truncate">
          {payload?.username} ({payload?.lvl})
        </span>
        <Button variant="outline" className={NAV_BUTTON_CLASS} onClick={handleLogout} aria-label="Log off">
          Log off
        </Button>
      </header>
      <div className="flex min-h-0 w-full flex-1">
        {isMobile ? (
          <MobileSidebar>
            <nav aria-label="Pages" className="flex flex-col gap-1 border-b border-gray-400 p-2">
              {pageButtons}
            </nav>
            {sidebarContent}
          </MobileSidebar>
        ) : (
          <aside aria-label="Sidebar" className="w-56 shrink-0 border border-gray-400 max-md:hidden lg:w-1/5">
            <Sidebar collapsible="none" className="w-full">
              {sidebarContent}
            </Sidebar>
          </aside>
        )}
        <main className="min-w-0 flex-1 overflow-auto border border-gray-400 p-4">
          {isMobile && title && <h1 className="sr-only">{title}</h1>}
          {children}
        </main>
      </div>
      <SelectProfileDialog
        open={isSelectProfileOpen}
        onOpenChange={setIsSelectProfileOpen}
        onAccept={handleProfileAccept}
      />
    </SidebarProvider>
  )
}
