import {
  Legend,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'
import type { CategoryCoverage } from '../../lib/types'

const MIN_AXES_FOR_RADAR = 3

export default function CategoryRadar({ categories }: { categories: CategoryCoverage[] }) {
  const relevant = categories.filter((item) => item.required > 0)

  if (relevant.length === 0) {
    return <p className="text-sm text-slate-500">No recognised skill categories in this job.</p>
  }

  if (relevant.length < MIN_AXES_FOR_RADAR) {
    return (
      <ul className="space-y-3">
        {relevant.map((item) => (
          <li key={item.category} className="space-y-1">
            <div className="flex justify-between text-sm">
              <span className="font-medium text-slate-700">{item.category}</span>
              <span className="text-slate-600">
                {item.matched}/{item.required}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-indigo-500"
                style={{ width: `${(item.coverage ?? 0) * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    )
  }

  const data = relevant.map((item) => ({
    category: item.category,
    required: item.required,
    matched: item.matched,
  }))
  const max = Math.max(...data.map((item) => item.required), 1)

  return (
    <div className="h-72" role="img" aria-label="Skill category coverage radar chart">
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data} outerRadius="70%">
          <PolarGrid />
          <PolarAngleAxis dataKey="category" tick={{ fontSize: 11 }} />
          <PolarRadiusAxis angle={90} domain={[0, max]} tick={false} axisLine={false} />
          <Radar
            name="Job asks for"
            dataKey="required"
            stroke="#dc2626"
            fill="#dc2626"
            fillOpacity={0.15}
          />
          <Radar
            name="You match"
            dataKey="matched"
            stroke="#16a34a"
            fill="#16a34a"
            fillOpacity={0.35}
          />
          <Tooltip />
          <Legend wrapperStyle={{ fontSize: 12 }} />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  )
}
