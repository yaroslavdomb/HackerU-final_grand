import { ArrowBigDown, ArrowBigUp } from "lucide-react"

import { TableHead } from "@/components/ui/table"
import type { SortDirection, SortState } from "@/lib/sort"

/** Column header with two arrows: sort ascending and descending. */
export function SortableHead<K extends string>({
  column,
  label,
  sort,
  onSort,
}: {
  column: K
  label: string
  sort: SortState<K>
  onSort: (sort: SortState<K>) => void
}) {
  const isActive = sort.key === column
  function renderButton(direction: SortDirection) {
    const isCurrent = isActive && sort.direction === direction
    const Icon = direction === "asc" ? ArrowBigUp : ArrowBigDown
    return (
      <button
        type="button"
        className={isCurrent ? "text-black" : "text-gray-400"}
        aria-label={`Sort by ${label} ${direction === "asc" ? "ascending" : "descending"}`}
        aria-pressed={isCurrent}
        onClick={() => onSort({ key: column, direction })}
      >
        <Icon className="size-3" strokeWidth={isCurrent ? 4 : 2} />
      </button>
    )
  }
  return (
    <TableHead aria-sort={isActive ? (sort.direction === "asc" ? "ascending" : "descending") : undefined}>
      <div className="flex items-center gap-1">
        {label}
        <span className="flex">
          {renderButton("asc")}
          {renderButton("desc")}
        </span>
      </div>
    </TableHead>
  )
}
