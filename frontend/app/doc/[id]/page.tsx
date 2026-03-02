'use client'
import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import Chat from '@/components/Chat'
import { getDocument, type DocumentDetail } from '@/lib/api'

function formatBytes(b: number) {
    if (b < 1024) return `${b} B`
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`
    return `${(b / (1024 * 1024)).toFixed(2)} MB`
}

export default function DocPage() {
    const { id } = useParams<{ id: string }>()
    const docId = Number(id)
    const router = useRouter()
    const [doc, setDoc] = useState<DocumentDetail | null>(null)
    const [loading, setLoading] = useState(true)

    useEffect(() => {
        if (!id) return
        getDocument(docId)
            .then(setDoc)
            .catch(() => router.push('/dashboard'))
            .finally(() => setLoading(false))
    }, [id])

    if (loading) {
        return (
            <div className="min-h-screen flex items-center justify-center text-slate-400">
                Loading document…
            </div>
        )
    }

    if (!doc) return null

    return (
        <main className="min-h-screen flex flex-col">
            {/* Top bar */}
            <header className="flex items-center gap-4 px-6 py-4 border-b border-white/10 bg-slate-900/50 backdrop-blur">
                <Link href="/dashboard" className="text-slate-400 hover:text-white transition text-sm">
                    ← Dashboard
                </Link>
                <div className="flex-1 min-w-0">
                    <h1 className="font-semibold text-white truncate">{doc.name}</h1>
                    <p className="text-xs text-slate-400">
                        {doc.num_chunks} chunks · {formatBytes(doc.file_size)}
                    </p>
                </div>
            </header>

            {/* Split view */}
            <div className="flex flex-1 overflow-hidden divide-x divide-white/10">
                {/* Left: Document preview */}
                <aside className="w-1/3 min-w-[240px] overflow-y-auto p-6 bg-slate-900/30">
                    <h2 className="text-sm font-semibold text-slate-300 mb-3 uppercase tracking-wider">Document Preview</h2>
                    {doc.preview ? (
                        <pre className="text-slate-400 text-sm leading-relaxed whitespace-pre-wrap font-sans">
                            {doc.preview}
                            {doc.preview.length >= 500 && (
                                <span className="text-slate-600"> …(truncated)</span>
                            )}
                        </pre>
                    ) : (
                        <p className="text-slate-500 text-sm">No preview available.</p>
                    )}
                </aside>

                {/* Right: Chat */}
                <section className="flex-1 flex flex-col overflow-hidden">
                    <Chat documentId={docId} />
                </section>
            </div>
        </main>
    )
}
