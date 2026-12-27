import { formatDateParts } from "@/lib/view"

/** Date on the first line, time on the second one. */
export function DateTime({ value }: { value: string | null }) {
  const [date, time] = formatDateParts(value)
  if (!date) {
    return null
  }
  return (
    <>
      {date}
      <br />
      {time}
    </>
  )
}
