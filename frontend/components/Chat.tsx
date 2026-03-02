'use client'
import { useEffect, useRef, useState } from 'react'
import { getChatHistory, ask, type ChatMessage, type SourceExcerpt } from '@/lib/api'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

interface Props {
    documentId: number
}

export default function Chat({ documentId }: Props) {
    const [messages, setMessages] = useState<ChatMessage[]>([])
    const [input, setInput] = useState('')
    const [topK, setTopK] = useState(5)
    const [streaming, setStreaming] = useState(false)
    const [loading, setLoading] = useState(false)
    const [streamBuffer, setStreamBuffer] = useState('')
    const bottomRef = useRef<HTMLDivElement>(null)

    // Load history on mount
    useEffect(() => {
        getChatHistory(documentId).then(setMessages).catch(console.error)
    }, [documentId])

    // Auto-scroll
    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages, streamBuffer])

    const sendMessage = async () => {
        if (!input.trim() || loading) return
        const question = input.trim()
        setInput('')
        setLoading(true)

        // Optimistically add user message
        const userMsg: ChatMessage = {
            id: Date.now(),
            role: 'user',
            content: question,
            sources: [],
            created_at: new Date().toISOString(),
        }
        setMessages((prev) => [...prev, userMsg])

        try {
            if (streaming) {
                await handleSSE(question)
            } else {
                const res = await ask(question, documentId, topK)
                const assistantMsg: ChatMessage = {
                    id: Date.now() + 1,
                    role: 'assistant',
                    content: res.answer,
                    sources: res.sources,
                    created_at: new Date().toISOString(),
                }
                setMessages((prev) => [...prev, assistantMsg])
            }
        } catch (err) {
            setMessages((prev) => [
                ...prev,
                { id: Date.now() + 2, role: 'assistant', content: '⚠️ Error: could not get a response.', sources: [], created_at: new Date().toISOString() },
            ])
        } finally {
            setLoading(false)
        }
    }

    const handleSSE = (question: string) =>
        new Promise<void>((resolve, reject) => {
            const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : ''
            const params = new URLSearchParams({
                question,
                document_id: String(documentId),
                top_k: String(topK),
            })
            // Note: EventSource doesn't support Auth headers; for production use cookies or proxy
            const url = `${API_URL}/api/v1/ask/stream?${params}`
            // We append token as header workaround via fetch + ReadableStream
            let collected = ''
            fetch(url, { headers: { Authorization: `Bearer ${token}` } })
                .then((res) => {
                    const reader = res.body!.getReader()
                    const decoder = new TextDecoder()
                    function read() {
                        reader.read().then(({ done, value }) => {
                            if (done) {
                                setMessages((prev) => [
                                    ...prev,
                                    { id: Date.now(), role: 'assistant', content: collected, sources: [], created_at: new Date().toISOString() },
                                ])
                                setStreamBuffer('')
                                resolve()
                                return
                            }
                            const text = decoder.decode(value)
                            const lines = text.split('\n')
                            for (const line of lines) {
                                if (line.startsWith('data: ')) {
                                    const payload = line.slice(6).trim()
                                    if (payload === '[DONE]') return
                                    try {
                                        const json = JSON.parse(payload)
                                        if (json.token) {
                                            collected += json.token
                                            setStreamBuffer(collected)
                                        }
                                    } catch { }
                                }
                            }
                            read()
                        })
                    }
                    read()
                })
                .catch(reject)
        })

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
            if (y > 270) { doc.addPage(); y = 20 }
        }
        doc.save(`chat-${documentId}.pdf`)
    }

    return (
        <div className="flex flex-col h-full bg-slate-950">
            {/* Controls */}
            <div className="flex items-center gap-4 px-4 py-3 border-b border-white/10 bg-slate-900/40">
                <span className="text-xs text-slate-400">Top-K:</span>
                <input
                    type="range" min={1} max={10} value={topK}
                    onChange={(e) => setTopK(Number(e.target.value))}
                    className="w-24 accent-brand-500"
                />
                <span className="text-xs text-white font-mono w-4">{topK}</span>

                <label className="ml-auto flex items-center gap-2 text-xs text-slate-400 cursor-pointer">
                    <input
                        type="checkbox"
                        checked={streaming}
                        onChange={(e) => setStreaming(e.target.checked)}
                        className="accent-brand-500"
                    />
                    Stream
                </label>

                <button onClick={exportPDF} className="btn-ghost text-xs py-1.5 px-3">
                    Export PDF
                </button>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {messages.length === 0 && !streamBuffer && (
                    <div className="text-center text-slate-500 pt-16">
                        <div className="text-4xl mb-2">💬</div>
                        Ask a question about this document
                    </div>
                )}

                {messages.map((msg) => (
                    <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                        <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${msg.role === 'user'
                                ? 'bg-brand-600 text-white rounded-br-sm'
                                : 'bg-white/5 border border-white/10 text-slate-200 rounded-bl-sm'
                            }`}>
                            <p className="whitespace-pre-wrap">{msg.content}</p>
                            {msg.role === 'assistant' && msg.sources?.length > 0 && (
                                <div className="mt-3 pt-3 border-t border-white/10 space-y-1.5">
                                    <p className="text-xs text-slate-500 font-semibold uppercase tracking-wider">Sources</p>
                                    {msg.sources.map((s, i) => (
                                        <div key={i} className="text-xs text-slate-400 bg-white/5 rounded-lg px-3 py-2">
                                            <span className="text-brand-400 font-mono">Chunk {s.chunk_index}</span>
                                            {s.score != null && <span className="ml-2 text-slate-600">({(s.score * 100).toFixed(0)}%)</span>}
                                            <p className="mt-0.5 text-slate-500">{s.excerpt.slice(0, 120)}…</p>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                ))}

                {/* Streaming indicator */}
                {streamBuffer && (
                    <div className="flex justify-start">
                        <div className="max-w-[80%] rounded-2xl rounded-bl-sm px-4 py-3 text-sm bg-white/5 border border-white/10 text-slate-200">
                            <p className="whitespace-pre-wrap">{streamBuffer}</p>
                            <span className="inline-block w-1.5 h-4 bg-brand-400 animate-pulse ml-0.5 rounded-full" />
                        </div>
                    </div>
                )}

                {loading && !streamBuffer && (
                    <div className="flex justify-start">
                        <div className="rounded-2xl rounded-bl-sm px-4 py-3 bg-white/5 border border-white/10">
                            <div className="flex gap-1.5">
                                {[0, 1, 2].map((i) => (
                                    <div
                                        key={i}
                                        className="w-2 h-2 bg-brand-400 rounded-full animate-bounce"
                                        style={{ animationDelay: `${i * 0.15}s` }}
                                    />
                                ))}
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
                        className="input flex-1"
                        placeholder="Ask a question about this document…"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && sendMessage()}
                        disabled={loading}
                    />
                    <button
                        onClick={sendMessage}
                        disabled={loading || !input.trim()}
                        className="btn-primary px-5"
                    >
                        Send
                    </button>
                </div>
            </div>
        </div>
    )
}
