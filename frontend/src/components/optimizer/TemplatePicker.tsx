import { TEMPLATES } from '../../lib/optimizer'
import type { TemplateName } from '../../lib/types'

export default function TemplatePicker({
  value,
  onChange,
}: {
  value: TemplateName
  onChange: (template: TemplateName) => void
}) {
  return (
    <fieldset className="grid gap-3 sm:grid-cols-3">
      <legend className="sr-only">Template</legend>
      {TEMPLATES.map((template) => {
        const selected = template.key === value
        return (
          <label
            key={template.key}
            className={`cursor-pointer rounded-lg border p-3 text-sm ${
              selected
                ? 'border-indigo-500 bg-indigo-50 ring-1 ring-indigo-500'
                : 'border-slate-200 bg-white hover:bg-slate-50'
            }`}
          >
            <input
              type="radio"
              name="template"
              value={template.key}
              checked={selected}
              onChange={() => onChange(template.key)}
              className="sr-only"
            />
            <span className="block font-semibold text-slate-900">{template.label}</span>
            <span className="block text-xs text-slate-600">{template.description}</span>
          </label>
        )
      })}
    </fieldset>
  )
}
