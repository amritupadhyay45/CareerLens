import { useEffect, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent, ReactNode } from 'react'
import { useFetch } from '../../hooks/useFetch'
import { api } from '../../lib/api'
import { getErrorMessage } from '../../lib/errors'
import type { ChatMessage } from '../../lib/types'
import Alert from '../Alert'
import FormattedText from '../FormattedText'

const MAX_LENGTH = 1000
const SUGGESTIONS = [
  'What should I learn first for this job?',
  'Rewrite my summary for this role.',
  'How would I explain my biggest skill gap in an interview?',
]

interface Thread {
  messages: ChatMessage[]
}

export default function ChatPanel({ analysisId }: { analysisId: string }) {
  const { data, error, loading, setData } = useFetch<Thread>(`/analyses/${analysisId}/chat`)
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState<string | null>(null)
  const [sendError, setSendError] = useState<string | null>(null)
  const listRef = useRef<HTMLDivElement>(null)

  const messages = data?.messages ?? []

  useEffect(() => {
    const list = listRef.current
    if (list) list.scrollTop = list.scrollHeight
  }, [messages.length, pending])

  const send = async (text: string) => {
    const message = text.trim()
    if (!message || pending !== null) return
    setSendError(null)
    setPending(message)
    setDraft('')
    try {
      const response = await api.post<Thread>(`/analyses/${analysisId}/chat`, { message })
      setData({ messages: [...messages, ...response.data.messages] })
    } catch (err) {
      setSendError(getErrorMessage(err, 'Could not get an answer.'))
      setDraft(message)
    } finally {
      setPending(null)
    }
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    void send(draft)
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void send(draft)
    }
  }

  const handleClear = async () => {
    if (!window.confirm('Delete this conversation?')) return
    try {
      await api.delete(`/analyses/${analysisId}/chat`)
      setData({ messages: [] })
    } catch (err) {
      setSendError(getErrorMessage(err, 'Could not clear the conversation.'))
    }
  }

  if (loading) return <p className="text-sm text-slate-500">Loading conversation…</p>
  if (error) return <Alert>{error}</Alert>

  return (
    <div className="space-y-3">
      <div
        ref={listRef}
        aria-live="polite"
        className="max-h-96 min-h-32 space-y-3 overflow-y-auto rounded-lg bg-slate-50 p-4"
      >
        {messages.length === 0 && pending === null && (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">
              Ask about this resume and job. Answers use only what is in your resume, the
              posting and the results above.
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => void send(suggestion)}
                  className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs text-slate-700 hover:bg-slate-100"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message) => (
          <Bubble key={message.id} role={message.role}>
            {message.role === 'assistant' ? (
              <FormattedText text={message.content} />
            ) : (
              <p className="whitespace-pre-wrap">{message.content}</p>
            )}
          </Bubble>
        ))}

        {pending !== null && (
          <>
            <Bubble role="user">
              <p className="whitespace-pre-wrap">{pending}</p>
            </Bubble>
            <p role="status" className="text-xs text-slate-500">
              Thinking…
            </p>
          </>
        )}
      </div>

      {sendError && <Alert>{sendError}</Alert>}

      <form onSubmit={handleSubmit} className="space-y-2">
        <label htmlFor="chat-input" className="sr-only">
          Your question
        </label>
        <textarea
          id="chat-input"
          rows={2}
          maxLength={MAX_LENGTH}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={pending !== null}
          placeholder="Ask a question about this analysis (Enter to send, Shift+Enter for a new line)"
          className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:opacity-60"
        />
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-slate-500">
            {draft.length}/{MAX_LENGTH} · AI answers can be wrong; check them before using.
          </span>
          <div className="flex gap-2">
            {messages.length > 0 && (
              <button
                type="button"
                onClick={handleClear}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
              >
                Clear
              </button>
            )}
            <button
              type="submit"
              disabled={pending !== null || draft.trim() === ''}
              className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {pending !== null ? 'Sending…' : 'Send'}
            </button>
          </div>
        </div>
      </form>
    </div>
  )
}

function Bubble({ role, children }: { role: ChatMessage['role']; children: ReactNode }) {
  const mine = role === 'user'
  return (
    <div className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
          mine ? 'bg-indigo-600 text-white' : 'bg-white text-slate-800 ring-1 ring-slate-200'
        }`}
      >
        <span className="sr-only">{mine ? 'You: ' : 'Assistant: '}</span>
        {children}
      </div>
    </div>
  )
}
