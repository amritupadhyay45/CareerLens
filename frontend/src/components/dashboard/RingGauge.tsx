import { scoreColor } from '../../lib/score'

interface RingGaugeProps {
  value: number | null
  label: string
  size?: number
  stroke?: number
  big?: boolean
}

export default function RingGauge({
  value,
  label,
  size = 96,
  stroke = 9,
  big = false,
}: RingGaugeProps) {
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const clamped = value === null ? 0 : Math.max(0, Math.min(100, value))
  const offset = circumference * (1 - clamped / 100)
  const display = value === null ? 'n/a' : value.toFixed(0)

  return (
    <div className="flex flex-col items-center gap-2">
      <div
        className="relative"
        style={{ width: size, height: size }}
        role="img"
        aria-label={`${label}: ${value === null ? 'not available' : `${display} out of 100`}`}
      >
        <svg width={size} height={size} className="-rotate-90">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="currentColor"
            className="text-slate-200"
            strokeWidth={stroke}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={scoreColor(clamped)}
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-[stroke-dashoffset] duration-700"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={`font-bold text-slate-900 ${big ? 'text-4xl' : 'text-xl'}`}>
            {display}
          </span>
          {big && <span className="text-xs text-slate-500">out of 100</span>}
        </div>
      </div>
      <span className="text-center text-xs font-medium text-slate-600">{label}</span>
    </div>
  )
}
