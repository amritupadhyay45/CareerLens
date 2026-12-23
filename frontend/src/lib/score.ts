// Colour bands are a visual aid only; they are not calibrated hiring thresholds.
export function scoreColor(score: number): string {
  if (score >= 70) return '#16a34a'
  if (score >= 45) return '#b45309'
  return '#dc2626'
}

export function scoreBand(score: number): string {
  if (score >= 70) return 'Strong overlap'
  if (score >= 45) return 'Partial overlap'
  return 'Limited overlap'
}
