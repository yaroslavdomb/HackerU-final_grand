import { ArrowBigDown, ArrowBigUp, ChevronDown } from "lucide-react"

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { SidebarMenuButton, SidebarMenuItem, useSidebar } from "@/components/ui/sidebar"
import type { SortState } from "@/lib/sort"

/** Phones only: the tables are shown as cards without headers, so the sort column is selected here. */
export function SortByMenu<K extends string>({
  columns,
  sort,
  onSort,
}: {
  columns: readonly { key: K; label: string }[]
  sort: SortState<K>
  onSort: (sort: SortState<K>) => void
}) {
  const { isMobile, setOpenMobile } = useSidebar()
  const Icon = sort.direction === "asc" ? ArrowBigUp : ArrowBigDown

  if (!isMobile) {
    return null
  }

  function handleSelect(key: K) {
    onSort({ key, direction: key === sort.key && sort.direction === "asc" ? "desc" : "asc" })
    setOpenMobile(false)
  }

  return (
    <SidebarMenuItem>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<SidebarMenuButton className="rounded-md border border-gray-400 bg-blue-100" />}
        >
          Sort by
          <ChevronDown className="ml-auto" />
        </DropdownMenuTrigger>
        <DropdownMenuContent>
          {columns.map((column) => (
            <DropdownMenuItem key={column.key} onClick={() => handleSelect(column.key)}>
              {column.label}
              {column.key === sort.key && (
                <Icon className="ml-auto" aria-label={sort.direction === "asc" ? "ascending" : "descending"} />
              )}
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
    </SidebarMenuItem>
  )
}
