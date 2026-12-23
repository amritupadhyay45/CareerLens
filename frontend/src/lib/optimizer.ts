import { api } from './api'
import type { BulletItem, OptimizedContent, TemplateName } from './types'

export const TEMPLATES: { key: TemplateName; label: string; description: string }[] = [
  { key: 'classic', label: 'Classic', description: 'Serif type, centered name, ruled headings' },
  { key: 'modern', label: 'Modern', description: 'Sans-serif with an accent colour' },
  { key: 'professional', label: 'Professional', description: 'Compact, divider lines between sections' },
]

const keepBullets = (bullets: BulletItem[]) => bullets.filter((bullet) => bullet.text.trim() !== '')

/** Drops blank rows so the server's validation never rejects an unfinished edit. */
export function cleanContent(content: OptimizedContent): OptimizedContent {
  return {
    ...content,
    skills: content.skills.map((skill) => skill.trim()).filter(Boolean),
    certifications: content.certifications.map((item) => item.trim()).filter(Boolean),
    experience: content.experience.map((entry) => ({ ...entry, bullets: keepBullets(entry.bullets) })),
    projects: content.projects.map((entry) => ({ ...entry, bullets: keepBullets(entry.bullets) })),
  }
}

export async function renderPdf(
  analysisId: string,
  content: OptimizedContent,
  template: TemplateName,
): Promise<Blob> {
  const response = await api.post<Blob>(
    `/analyses/${analysisId}/optimized/pdf`,
    { content, template },
    { responseType: 'blob' },
  )
  return response.data
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
