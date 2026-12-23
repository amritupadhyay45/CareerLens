import {
  PolarAngleAxis,
  RadialBar,
  RadialBarChart,
  ResponsiveContainer,
} from 'recharts'
import { scoreColor } from '../lib/score'

export default function ScoreGauge({ score }: { score: number }) {
  const data = [{ name: 'Match score', value: score }]

  return (
    <div
      className="relative h-48 w-48"
      role="img"
      aria-label={`Match score ${score.toFixed(0)} out of 100`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <RadialBarChart
          data={data}
          innerRadius="78%"
          outerRadius="100%"
          startAngle={90}
          endAngle={-270}
        >
          <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
          <RadialBar
            dataKey="value"
            background={{ fill: '#e2e8f0' }}
            cornerRadius={12}
            fill={scoreColor(score)}
          />
        </RadialBarChart>
      </ResponsiveContainer>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-4xl font-bold text-slate-900">{score.toFixed(0)}</span>
        <span className="text-xs text-slate-500">out of 100</span>
      </div>
    </div>
  )
}
