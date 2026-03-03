'use client'
import { useEffect, useRef, useState, useCallback } from 'react'
import { getChatHistory, type ChatMessage, type SourceExcerpt } from '@/lib/api'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// Monotonic counter for stable React keys (avoids Date.now() collisions)
let _msgId = 0
const nextId = () => ++_msgId

interface Props {
    documentId: number
}

export default function Chat({ documentId }: Props) {
    const [messages, setMessages] = useState<ChatMessage[]>([])
    const [input, setInput] = useState('')
    const [loading, setLoading] = useState(false)
    const [streamBuffer, setStreamBuffer] = useState('')
    const bottomRef = useRef<HTMLDivElement>(null)
    const readerRef = useRef<ReadableStreamDefaultReader<Uint8Array> | null>(null)
    const loadingRef = useRef(false) // mirrors loading state for use inside closures

    // Load history on mount
    useEffect(() => {
        getChatHistory(documentId).then(setMessages).catch(console.error)
    }, [documentId])

    // Auto-scroll on new messages or stream buffer change
    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages, streamBuffer])

    // Cleanup stream reader when component unmounts
    useEffect(() => {
        return () => {
            readerRef.current?.cancel().catch(() => { })
        }
    }, [])

    // ─── Safe loading setter (keeps ref in sync) ───────────────
    const setLoadingSafe = useCallback((val: boolean) => {
        loadingRef.current = val
        setLoading(val)
    }, [])

    // ─── Append a completed assistant message ──────────────────
    const finalizeMessage = useCallback((content: string, sources: SourceExcerpt[] = []) => {
        if (!content.trim()) return
        setMessages(prev => [
            ...prev,
            {
                id: nextId(),
                role: 'assistant',
                content: content.trim(),
                sources,
                created_at: new Date().toISOString(),
            }
        ])
        setStreamBuffer('')
    }, [])

    // ─── Core SSE streaming ────────────────────────────────────
    const streamQuestion = useCallback((question: string): Promise<void> => {
        return new Promise<void>((resolve, reject) => {
            const token =
                typeof window !== 'undefined' ? localStorage.getItem('access_token') ?? '' : ''

            const params = new URLSearchParams({
                question,
                document_id: String(documentId),
            })
            const url = `${API_URL}/api/v1/ask/stream?${params}`

            let collected = ''
            let resolved = false

            const done = (content: string) => {
                if (resolved) return
                resolved = true
                finalizeMessage(content)
                resolve()
            }

            fetch(url, {
                headers: { Authorization: `Bearer ${token}` },
            })
                .then(res => {
                    if (!res.ok) {
                        reject(new Error(`Server returned ${res.status}`))
                        return
                    }
                    if (!res.body) {
                        reject(new Error('No response body'))
                        return
                    }

                    const reader = res.body.getReader()
                    readerRef.current = reader
                    const decoder = new TextDecoder()

                    const pump = (): void => {
                        reader
                            .read()
                            .then(({ done: streamDone, value }) => {
                                if (streamDone) {
                                    // Stream closed naturally — finalize with whatever we have
                                    done(collected)
                                    return
                                }

                                const text = decoder.decode(value, { stream: true })

                                // Split by newlines; SSE lines begin with "data: "
                                for (const raw of text.split('\n')) {
                                    const line = raw.trim()
                                    if (!line.startsWith('data: ')) continue

                                    const payload = line.slice(6).trim()

                                    // ── End-of-stream sentinel ──────────────
                                    if (payload === '[DONE]') {
                                        done(collected) // ← THE FIX: must resolve here
                                        return          // stop pumping — resolved already
                                    }

                                    try {
                                        const json = JSON.parse(payload)
                                        if (json.error) {
                                            reject(new Error(json.error))
                                            return
                                        }
                                        if (json.token) {
                                            collected += json.token
                                            setStreamBuffer(collected)
                                        }
                                    } catch {
                                        // Malformed SSE line — ignore
                                    }
                                }

                                pump() // read next chunk
                            })
                            .catch(err => {
                                if (!resolved) reject(err)
                            })
                    }

                    pump()
                })
                .catch(err => {
                    if (!resolved) reject(err)
                })
        })
    }, [documentId, finalizeMessage])

    // ─── Send message ──────────────────────────────────────────
    const sendMessage = useCallback(async () => {
        if (!input.trim() || loadingRef.current) return

        const question = input.trim()
        setInput('')
        setLoadingSafe(true)
        setStreamBuffer('')

        // Optimistic user bubble
        setMessages(prev => [
            ...prev,
            {
                id: nextId(),
                role: 'user',
                content: question,
                sources: [],
                created_at: new Date().toISOString(),
            }
        ])

        try {
            await streamQuestion(question)
        } catch (err: unknown) {
            const msg = err instanceof Error ? err.message : 'Unknown error'
            finalizeMessage(`⚠️ Error: ${msg}`)
        } finally {
            setLoadingSafe(false)
            setStreamBuffer('')
        }
    }, [input, streamQuestion, finalizeMessage, setLoadingSafe])

    // ─── Enter key handler ─────────────────────────────────────
    const handleKeyDown = useCallback(
        (e: React.KeyboardEvent<HTMLInputElement>) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                sendMessage()
            }
        },
        [sendMessage]
    )

    // ─── PDF export ────────────────────────────────────────────
    const exportPDF = async () => {
        const { jsPDF } = await import('jspdf')
        const doc = new jsPDF()
        let y = 20
        doc.setFontSize(16)
        doc.text('Chat Export', 20, y)
        y += 10
        doc.setFontSize(10)
        for (const msg of messages) {
            const label = msg.role === 'user' ? 'You' : 'Assistant'
            const lines = doc.splitTextToSize(`${label}: ${msg.content}`, 160)
            doc.text(lines, 20, y)
            y += lines.length * 5 + 4
            if (y > 270) {
                doc.addPage()
                y = 20
            }
        }
        doc.save(`chat-${documentId}.pdf`)
    }

    // ─── Render ────────────────────────────────────────────────
    return (
        <div className="flex flex-col h-full bg-slate-950">
            {/* Toolbar — Export only, no top-K or stream controls */}
            <div className="flex items-center justify-end px-4 py-2.5 border-b border-white/10 bg-slate-900/40">
                <button onClick={exportPDF} className="btn-ghost text-xs py-1.5 px-3">
                    Export PDF
                </button>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {messages.length === 0 && !streamBuffer && (
                    <div className="text-center text-slate-500 pt-16">
                        <div className="text-4xl mb-2">💬</div>
                        <p className="text-sm">Ask a question about this document</p>
                        <p className="text-xs text-slate-600 mt-1">Responses stream in real-time</p>
                    </div>
                )}

                {messages.map(msg => (
                    <div
                        key={msg.id}
                        className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                    >
                        <div
                            className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${msg.role === 'user'
                                    ? 'bg-brand-600 text-white rounded-br-sm'
                                    : 'bg-white/5 border border-white/10 text-slate-200 rounded-bl-sm'
                                }`}
                        >
                            <p className="whitespace-pre-wrap">{msg.content}</p>

                            {/* Source citations */}
                            {msg.role === 'assistant' && msg.sources?.length > 0 && (
                                <div className="mt-3 pt-3 border-t border-white/10 space-y-1.5">
                                    <p className="text-xs text-slate-500 font-semibold uppercase tracking-wider">
                                        Sources
                                    </p>
                                    {msg.sources.map((s, i) => (
                                        <div
                                            key={i}
                                            className="text-xs text-slate-400 bg-white/5 rounded-lg px-3 py-2"
                                        >
                                            <span className="text-brand-400 font-mono">
                                                Chunk {s.chunk_index}
                                            </span>
                                            {s.score != null && (
                                                <span className="ml-2 text-slate-600">
                                                    ({(s.score * 100).toFixed(0)}%)
                                                </span>
                                            )}
                                            <p className="mt-0.5 text-slate-500">
                                                {s.excerpt.slice(0, 120)}…
                                            </p>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                ))}

                {/* Live stream bubble */}
                {streamBuffer && (
                    <div className="flex justify-start">
                        <div className="max-w-[80%] rounded-2xl rounded-bl-sm px-4 py-3 text-sm bg-white/5 border border-white/10 text-slate-200">
                            <p className="whitespace-pre-wrap">{streamBuffer}</p>
                            <span className="inline-block w-1.5 h-4 bg-brand-400 animate-pulse ml-0.5 rounded-full" />
                        </div>
                    </div>
                )}

                {/* Typing indicator (loading but no stream yet) */}
                {loading && !streamBuffer && (
                    <div className="flex justify-start">
                        <div className="rounded-2xl rounded-bl-sm px-4 py-3 bg-white/5 border border-white/10">
                            <div className="flex gap-1.5 items-center">
                                {[0, 1, 2].map(i => (
                                    <div
                                        key={i}
                                        className="w-2 h-2 bg-brand-400 rounded-full animate-bounce"
                                        style={{ animationDelay: `${i * 0.15}s` }}
                                    />
                                ))}
                                <span className="text-xs text-slate-500 ml-1">Thinking…</span>
                            </div>
                        </div>
                    </div>
                )}

                <div ref={bottomRef} />
            </div>

            {/* Input */}
            <div className="p-4 border-t border-white/10 bg-slate-900/50">
                <div className="flex gap-3">
                    <input
                        id="chat-input"
                        className="input flex-1"
                        placeholder="Ask a question about this document…"
                        value={input}
                        onChange={e => setInput(e.target.value)}
                        onKeyDown={handleKeyDown}
                        disabled={loading}
                        autoComplete="off"
                    />
                    <button
                        id="send-btn"
                        onClick={sendMessage}
                        disabled={loading || !input.trim()}
                        className="btn-primary px-5"
                    >
                        {loading ? (
                            <span className="flex items-center gap-2">
                                <span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                Wait
                            </span>
                        ) : (
                            'Send'
                        )}
                    </button>
                </div>
                <p className="text-xs text-slate-600 mt-1.5 text-right">
                    Streaming • Powered by Gemini + Qdrant
                </p>
            </div>
        </div>
    )
}
