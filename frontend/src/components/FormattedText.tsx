import type { ReactNode } from 'react'

const BULLET = /^\s*[-*•]\s+/

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4 ? (
      <strong key={index}>{part.slice(2, -2)}</strong>
    ) : (
      part
    ),
  )
}

/**
 * Renders model output as plain text: paragraphs, "- " bullet lists and **bold**.
 * It builds React elements and never injects HTML, so markup in the text stays text.
 */
export default function FormattedText({ text }: { text: string }) {
  const blocks: ReactNode[] = []
  let bullets: string[] = []

  const flushBullets = () => {
    if (bullets.length === 0) return
    const items = bullets
    blocks.push(
      <ul key={`ul-${blocks.length}`} className="list-disc space-y-1 pl-5">
        {items.map((item, index) => (
          <li key={index}>{inline(item)}</li>
        ))}
      </ul>,
    )
    bullets = []
  }

  for (const line of text.split('\n')) {
    if (BULLET.test(line)) {
      bullets.push(line.replace(BULLET, ''))
      continue
    }
    flushBullets()
    if (line.trim()) blocks.push(<p key={`p-${blocks.length}`}>{inline(line)}</p>)
  }
  flushBullets()

  return <div className="space-y-2">{blocks}</div>
}
