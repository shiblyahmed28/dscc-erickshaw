/** A small line of the last values, drawn in the current text colour. Decorative: the number
 * beside it carries the meaning. */
export function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2) return null
  const top = Math.max(...values)
  const bottom = Math.min(...values)
  const span = top - bottom || 1
  const points = values
    .map((v, i) => `${(i / (values.length - 1)) * 100},${22 - ((v - bottom) / span) * 20}`)
    .join(' ')
  return (
    <svg
      aria-hidden
      viewBox="0 0 100 24"
      preserveAspectRatio="none"
      className="h-6 w-full"
      data-slot="sparkline"
    >
      <polyline
        points={points}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  )
}
