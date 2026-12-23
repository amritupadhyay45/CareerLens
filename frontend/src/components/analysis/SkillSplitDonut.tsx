import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'

interface Split {
  matched: number
  missing: number
  unrequired: number
}

const SLICES = [
  { key: 'matched', name: 'Matched', color: '#16a34a' },
  { key: 'missing', name: 'Missing', color: '#dc2626' },
  { key: 'unrequired', name: 'On resume, not asked for', color: '#64748b' },
] as const

export default function SkillSplitDonut({ split }: { split: Split }) {
  const data = SLICES.map((slice) => ({ ...slice, value: split[slice.key] })).filter(
    (slice) => slice.value > 0,
  )

  if (data.length === 0) {
    return <p className="text-sm text-slate-500">No skills to compare.</p>
  }

  return (
    <div className="h-72" role="img" aria-label="Matched, missing and unrequired skill counts">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            innerRadius="55%"
            outerRadius="80%"
            paddingAngle={2}
            stroke="none"
          >
            {data.map((slice) => (
              <Cell key={slice.key} fill={slice.color} />
            ))}
          </Pie>
          <Tooltip />
          <Legend wrapperStyle={{ fontSize: 12 }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  )
}
