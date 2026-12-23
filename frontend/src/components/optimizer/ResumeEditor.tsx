import { useState } from 'react'
import type { ChangeEvent, KeyboardEvent } from 'react'
import type { EducationItem, ExperienceItem, OptimizedContent, ProjectItem } from '../../lib/types'
import BulletEditor from './BulletEditor'

type TabKey = 'contact' | 'summary' | 'skills' | 'experience' | 'projects' | 'education'

const TABS: { key: TabKey; label: string }[] = [
  { key: 'contact', label: 'Contact' },
  { key: 'summary', label: 'Summary' },
  { key: 'skills', label: 'Skills' },
  { key: 'experience', label: 'Experience' },
  { key: 'projects', label: 'Projects' },
  { key: 'education', label: 'Education' },
]

const inputClass = 'w-full rounded-md border border-slate-300 px-3 py-2 text-sm'

function Field({
  label,
  value,
  onChange,
  maxLength,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  maxLength: number
}) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="font-medium text-slate-700">{label}</span>
      <input
        type="text"
        value={value}
        maxLength={maxLength}
        onChange={(event: ChangeEvent<HTMLInputElement>) => onChange(event.target.value)}
        className={inputClass}
      />
    </label>
  )
}

function replaceAt<T>(items: T[], index: number, next: T): T[] {
  return items.map((item, i) => (i === index ? next : item))
}

export default function ResumeEditor({
  content,
  onChange,
}: {
  content: OptimizedContent
  onChange: (content: OptimizedContent) => void
}) {
  const [tab, setTab] = useState<TabKey>('summary')
  const [newSkill, setNewSkill] = useState('')

  const patch = (changes: Partial<OptimizedContent>) => onChange({ ...content, ...changes })

  const addSkill = () => {
    const skill = newSkill.trim()
    if (!skill || content.skills.some((s) => s.toLowerCase() === skill.toLowerCase())) return
    patch({ skills: [...content.skills, skill] })
    setNewSkill('')
  }

  const onSkillKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault()
      addSkill()
    }
  }

  const setExperience = (index: number, next: ExperienceItem) =>
    patch({ experience: replaceAt(content.experience, index, next) })
  const setProject = (index: number, next: ProjectItem) =>
    patch({ projects: replaceAt(content.projects, index, next) })
  const setEducation = (index: number, next: EducationItem) =>
    patch({ education: replaceAt(content.education, index, next) })

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-1 border-b border-slate-200" role="tablist" aria-label="Resume sections">
        {TABS.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`-mb-px rounded-t-md px-3 py-2 text-sm font-medium ${
              tab === key
                ? 'border-x border-t border-slate-200 bg-white text-indigo-700'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'contact' && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Name" maxLength={120} value={content.header.name ?? ''}
            onChange={(name) => patch({ header: { ...content.header, name } })} />
          <Field label="Email" maxLength={254} value={content.header.email ?? ''}
            onChange={(email) => patch({ header: { ...content.header, email } })} />
          <Field label="Phone" maxLength={40} value={content.header.phone ?? ''}
            onChange={(phone) => patch({ header: { ...content.header, phone } })} />
          <Field label="Links (comma separated)" maxLength={500} value={content.header.links.join(', ')}
            onChange={(value) =>
              patch({
                header: {
                  ...content.header,
                  links: value.split(',').map((link) => link.trim()).filter(Boolean).slice(0, 5),
                },
              })
            } />
        </div>
      )}

      {tab === 'summary' && (
        <div className="space-y-2">
          <label htmlFor="summary" className="text-sm font-medium text-slate-700">
            Professional summary
          </label>
          <textarea
            id="summary"
            rows={6}
            maxLength={1000}
            value={content.summary}
            onChange={(event) => patch({ summary: event.target.value, summary_new_terms: [] })}
            className={inputClass}
          />
          {content.summary_new_terms.length > 0 && (
            <p className="text-xs text-amber-700">
              New wording to double-check: <strong>{content.summary_new_terms.join(', ')}</strong>
            </p>
          )}
          <p className="text-xs text-slate-500">{content.summary.length}/1000 characters</p>
        </div>
      )}

      {tab === 'skills' && (
        <div className="space-y-3">
          <ul className="flex flex-wrap gap-2">
            {content.skills.map((skill, index) => (
              <li key={`${skill}-${index}`} className="flex items-center gap-1 rounded-full bg-slate-100 py-1 pl-3 pr-1 text-sm text-slate-800">
                {skill}
                <button
                  type="button"
                  aria-label={`Remove ${skill}`}
                  onClick={() => patch({ skills: content.skills.filter((_, i) => i !== index) })}
                  className="h-5 w-5 rounded-full text-slate-500 hover:bg-slate-200"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
          <div className="flex gap-2">
            <label htmlFor="new-skill" className="sr-only">Add a skill</label>
            <input
              id="new-skill"
              type="text"
              maxLength={60}
              value={newSkill}
              onChange={(event) => setNewSkill(event.target.value)}
              onKeyDown={onSkillKey}
              placeholder="Add a skill you really have"
              className={inputClass}
            />
            <button type="button" onClick={addSkill} className="rounded-md border border-slate-300 px-3 text-sm text-slate-700 hover:bg-slate-100">
              Add
            </button>
          </div>
          <p className="text-xs text-slate-500">Only list skills you can discuss in an interview.</p>
        </div>
      )}

      {tab === 'experience' && (
        <div className="space-y-6">
          {content.experience.length === 0 && <p className="text-sm text-slate-500">No experience entries were found. Regenerate, or add one yourself.</p>}
          {content.experience.map((entry, index) => (
            <section key={index} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Title" maxLength={150} value={entry.title} onChange={(title) => setExperience(index, { ...entry, title })} />
                <Field label="Organization" maxLength={150} value={entry.organization} onChange={(organization) => setExperience(index, { ...entry, organization })} />
                <Field label="Dates" maxLength={60} value={entry.dates} onChange={(dates) => setExperience(index, { ...entry, dates })} />
              </div>
              <BulletEditor bullets={entry.bullets} onChange={(bullets) => setExperience(index, { ...entry, bullets })} />
            </section>
          ))}
          <button
            type="button"
            onClick={() => patch({ experience: [...content.experience, { title: '', organization: '', dates: '', bullets: [] }] })}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
          >
            Add experience entry
          </button>
        </div>
      )}

      {tab === 'projects' && (
        <div className="space-y-6">
          {content.projects.length === 0 && <p className="text-sm text-slate-500">No project entries were found. Regenerate, or add one yourself.</p>}
          {content.projects.map((entry, index) => (
            <section key={index} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Project" maxLength={150} value={entry.name} onChange={(name) => setProject(index, { ...entry, name })} />
                <Field label="Technologies" maxLength={250} value={entry.technologies} onChange={(technologies) => setProject(index, { ...entry, technologies })} />
              </div>
              <BulletEditor bullets={entry.bullets} onChange={(bullets) => setProject(index, { ...entry, bullets })} />
            </section>
          ))}
          <button
            type="button"
            onClick={() => patch({ projects: [...content.projects, { name: '', technologies: '', bullets: [] }] })}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
          >
            Add project
          </button>
        </div>
      )}

      {tab === 'education' && (
        <div className="space-y-6">
          {content.education.length === 0 && <p className="text-sm text-slate-500">No education entries were found. Regenerate, or add one yourself.</p>}
          {content.education.map((entry, index) => (
            <section key={index} className="grid gap-3 sm:grid-cols-2">
              <Field label="Degree" maxLength={200} value={entry.degree} onChange={(degree) => setEducation(index, { ...entry, degree })} />
              <Field label="Institution" maxLength={200} value={entry.institution} onChange={(institution) => setEducation(index, { ...entry, institution })} />
              <Field label="Dates" maxLength={60} value={entry.dates} onChange={(dates) => setEducation(index, { ...entry, dates })} />
              <Field label="Details" maxLength={200} value={entry.details} onChange={(details) => setEducation(index, { ...entry, details })} />
            </section>
          ))}
          <button
            type="button"
            onClick={() => patch({ education: [...content.education, { degree: '', institution: '', dates: '', details: '' }] })}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
          >
            Add education entry
          </button>
          <div className="space-y-2">
            <h3 className="text-sm font-medium text-slate-700">Certifications</h3>
            {content.certifications.map((item, index) => (
              <div key={index} className="flex gap-2">
                <input
                  type="text"
                  aria-label={`Certification ${index + 1}`}
                  maxLength={200}
                  value={item}
                  onChange={(event) => patch({ certifications: replaceAt(content.certifications, index, event.target.value) })}
                  className={inputClass}
                />
                <button type="button" onClick={() => patch({ certifications: content.certifications.filter((_, i) => i !== index) })} className="rounded-md border border-red-200 px-3 text-sm text-red-700 hover:bg-red-50">
                  Remove
                </button>
              </div>
            ))}
            <button type="button" onClick={() => patch({ certifications: [...content.certifications, ''] })} className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100">
              Add certification
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
