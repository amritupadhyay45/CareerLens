import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { SkillDemand } from '../../lib/types'

export default function SkillDemandChart({ skills }: { skills: SkillDemand[] }) {
  if (skills.length === 0) {
    return <p className="text-sm text-slate-500">No skill data yet.</p>
  }

  return (
    <div style={{ height: Math.max(180, skills.length * 34 + 50) }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={skills} layout="vertical" margin={{ left: 8, right: 8 }}>
          <CartesianGrid strokeDasharray="3 3" horizontal={false} />
          <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
          <YAxis
            type="category"
            dataKey="skill"
            width={96}
            tick={{ fontSize: 11 }}
            interval={0}
          />
          <Tooltip />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="have" name="On your resume" stackId="demand" fill="#16a34a" />
          <Bar
            dataKey="missing"
            name="Missing"
            stackId="demand"
            fill="#dc2626"
            radius={[0, 4, 4, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
