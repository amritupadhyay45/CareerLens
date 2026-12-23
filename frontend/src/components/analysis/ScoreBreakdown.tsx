import { formatPercent } from '../../lib/format'
import type { Scoring } from '../../lib/types'

export default function ScoreBreakdown({ scoring }: { scoring: Scoring }) {
  return (
    <div className="space-y-4">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[520px] text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="py-2 pr-3 font-medium">Component</th>
              <th className="py-2 pr-3 text-right font-medium">Weight</th>
              <th className="py-2 pr-3 text-right font-medium">Result</th>
              <th className="py-2 text-right font-medium">Points</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {scoring.components.map((component) => {
              const measured = component.value !== null
              const rescaled = measured && component.weight_used !== component.nominal_weight
              return (
                <tr key={component.key} className="align-top">
                  <td className="py-3 pr-3">
                    <p className="font-medium text-slate-800">{component.label}</p>
                    <p className="mt-0.5 max-w-prose text-xs text-slate-600">{component.detail}</p>
                  </td>
                  <td className="whitespace-nowrap py-3 pr-3 text-right text-slate-700">
                    {component.nominal_weight}
                    {rescaled && (
                      <span className="block text-xs text-slate-500" title="Weight used after sharing out components that could not be measured">
                        counts as {component.weight_used}
                      </span>
                    )}
                  </td>
                  <td className="whitespace-nowrap py-3 pr-3 text-right text-slate-700">
                    {measured ? formatPercent(component.value ?? 0) : 'n/a'}
                  </td>
                  <td className="whitespace-nowrap py-3 text-right font-semibold text-slate-900">
                    {component.points.toFixed(1)}
                  </td>
                </tr>
              )
            })}
          </tbody>
          <tfoot>
            <tr className="border-t border-slate-300">
              <td className="py-3 pr-3 font-semibold text-slate-900">ATS-style match score</td>
              <td className="py-3 pr-3 text-right text-slate-700">100</td>
              <td />
              <td className="py-3 text-right text-lg font-bold text-slate-900">
                {scoring.overall.toFixed(1)}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="text-xs text-slate-600">
        Points = weight × result. Components marked n/a could not be measured for this posting;
        their weight is shared among the other job-fit components, and resume structure always
        keeps its 10 points. The weights are fixed heuristics, not trained values, and this is
        not the score of any real applicant tracking system.
      </p>
    </div>
  )
}
