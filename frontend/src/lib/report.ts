import { api } from './api'
import { downloadBlob } from './optimizer'

function slug(title: string | null): string {
  return (title ?? '').replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 50) || 'analysis'
}

export async function downloadAnalysisReport(analysisId: string, jobTitle: string | null): Promise<void> {
  const response = await api.get<Blob>(`/analyses/${analysisId}/report.pdf`, { responseType: 'blob' })
  downloadBlob(response.data, `careerlens-report-${slug(jobTitle)}.pdf`)
}
