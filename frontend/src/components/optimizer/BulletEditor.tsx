import { useState } from 'react'
import type { BulletItem } from '../../lib/types'

const MAX_BULLET = 500

const STATUS_LABEL: Record<BulletItem['status'], string> = {
  optimized: 'Rewritten',
  kept_original: 'Your wording',
  edited: 'Edited by you',
}

const STATUS_STYLE: Record<BulletItem['status'], string> = {
  optimized: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  kept_original: 'bg-slate-100 text-slate-700 ring-slate-200',
  edited: 'bg-amber-50 text-amber-700 ring-amber-200',
}

export default function BulletEditor({
  bullets,
  onChange,
}: {
  bullets: BulletItem[]
  onChange: (bullets: BulletItem[]) => void
}) {
  const [openOriginal, setOpenOriginal] = useState<number | null>(null)

  const update = (index: number, patch: Partial<BulletItem>) =>
    onChange(bullets.map((bullet, i) => (i === index ? { ...bullet, ...patch } : bullet)))

  return (
    <div className="space-y-3">
      {bullets.map((bullet, index) => (
        <div key={index} className="space-y-2 rounded-lg border border-slate-200 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span
              className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_STYLE[bullet.status]}`}
            >
              {STATUS_LABEL[bullet.status]}
            </span>
            <div className="flex gap-2 text-xs">
              {bullet.original && bullet.original !== bullet.text && (
                <button
                  type="button"
                  onClick={() => setOpenOriginal(openOriginal === index ? null : index)}
                  className="text-indigo-600 hover:underline"
                >
                  {openOriginal === index ? 'Hide original' : 'Show original'}
                </button>
              )}
              {bullet.original && bullet.original !== bullet.text && (
                <button
                  type="button"
                  onClick={() => update(index, { text: bullet.original ?? '', status: 'kept_original', new_terms: [] })}
                  className="text-slate-600 hover:underline"
                >
                  Restore original
                </button>
              )}
              <button
                type="button"
                onClick={() => onChange(bullets.filter((_, i) => i !== index))}
                className="text-red-600 hover:underline"
              >
                Remove
              </button>
            </div>
          </div>

          <label className="sr-only" htmlFor={`bullet-${index}`}>
            Bullet {index + 1}
          </label>
          <textarea
            id={`bullet-${index}`}
            rows={2}
            maxLength={MAX_BULLET}
            value={bullet.text}
            onChange={(event) => update(index, { text: event.target.value, status: 'edited', new_terms: [] })}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          />

          {bullet.new_terms.length > 0 && (
            <p className="text-xs text-amber-700">
              New wording to double-check: <strong>{bullet.new_terms.join(', ')}</strong>
            </p>
          )}
          {openOriginal === index && bullet.original && (
            <p className="rounded bg-slate-50 p-2 text-xs text-slate-600">
              <span className="font-medium text-slate-700">Original: </span>
              {bullet.original}
            </p>
          )}
        </div>
      ))}

      <button
        type="button"
        onClick={() => onChange([...bullets, { text: '', original: null, status: 'edited', new_terms: [] }])}
        className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
      >
        Add bullet
      </button>
    </div>
  )
}
