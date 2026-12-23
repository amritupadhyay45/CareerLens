const TONES = {
  good: 'bg-green-50 text-green-800 ring-green-200',
  bad: 'bg-red-50 text-red-800 ring-red-200',
  neutral: 'bg-slate-100 text-slate-700 ring-slate-200',
} as const

export default function SkillChips({
  skills,
  tone = 'neutral',
  emptyText = 'None',
}: {
  skills: string[]
  tone?: keyof typeof TONES
  emptyText?: string
}) {
  if (skills.length === 0) {
    return <p className="text-sm text-slate-500">{emptyText}</p>
  }
  return (
    <ul className="flex flex-wrap gap-2">
      {skills.map((skill) => (
        <li
          key={skill}
          className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}
        >
          {skill}
        </li>
      ))}
    </ul>
  )
}
