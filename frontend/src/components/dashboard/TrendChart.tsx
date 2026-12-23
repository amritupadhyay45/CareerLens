import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatDateTime } from '../../lib/format'
import type { TrendPoint } from '../../lib/types'

export default function TrendChart({ trend }: { trend: TrendPoint[] }) {
  const data = trend.map((point) => ({
    label: point.label,
    date: formatDateTime(point.created_at),
    score: Number(point.score.toFixed(1)),
  }))

  return (
    <div className="space-y-2">
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ left: -10, right: 8, top: 8 }}>
            <defs>
              <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#6366f1" stopOpacity={0.35} />
                <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 11 }}
              interval="preserveStartEnd"
              minTickGap={60}
            />
            <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
            <Tooltip
              formatter={(value) => [value, 'Score']}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.label ?? ''}
            />
            <Area
              type="monotone"
              dataKey="score"
              stroke="#6366f1"
              strokeWidth={2}
              fill="url(#trendFill)"
              dot={{ r: 3 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      {data.length < 2 && (
        <p className="text-xs text-slate-500">Run more analyses to see a trend over time.</p>
      )}
    </div>
  )
}
