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

function fileTypeInfo(filename: string): { icon: string; label: string } {
    const ext = filename.split('.').pop()?.toLowerCase() ?? ''
    const map: Record<string, { icon: string; label: string }> = {
        pdf: { icon: '📄', label: 'PDF' },
        docx: { icon: '📝', label: 'Word' },
        doc: { icon: '📝', label: 'Word' },
        xlsx: { icon: '📊', label: 'Excel' },
        xls: { icon: '📊', label: 'Excel' },
        pptx: { icon: '📑', label: 'PowerPoint' },
        ppt: { icon: '📑', label: 'PowerPoint' },
        csv: { icon: '🗂️', label: 'CSV' },
        txt: { icon: '📃', label: 'Text' },
        md: { icon: '📃', label: 'Markdown' },
        html: { icon: '🌐', label: 'HTML' },
        htm: { icon: '🌐', label: 'HTML' },
        rtf: { icon: '📝', label: 'RTF' },
        epub: { icon: '📚', label: 'EPUB' },
        png: { icon: '🖼️', label: 'Image' },
        jpg: { icon: '🖼️', label: 'Image' },
        jpeg: { icon: '🖼️', label: 'Image' },
        gif: { icon: '🖼️', label: 'Image' },
        bmp: { icon: '🖼️', label: 'Image' },
        webp: { icon: '🖼️', label: 'Image' },
        tiff: { icon: '🖼️', label: 'Image' },
        tif: { icon: '🖼️', label: 'Image' },
    }
    return map[ext] ?? { icon: '📄', label: ext.toUpperCase() }
}

export default function DocPage() {
    const { id } = useParams<{ id: string }>()
    const docId = Number(id)
    const router = useRouter()
    const [doc, setDoc] = useState<DocumentDetail | null>(null)
    const [loading, setLoading] = useState(true)
    const [previewExpanded, setPreviewExpanded] = useState(false)

    useEffect(() => {
        if (!id) return
        getDocument(docId)
            .then(setDoc)
            .catch(() => router.push('/dashboard'))
            .finally(() => setLoading(false))
    }, [id])

    if (loading) {
        return (
            <div className="h-screen flex items-center justify-center text-slate-400">
                Loading document…
            </div>
        )
    }
    if (!doc) return null

    const { icon, label } = fileTypeInfo(doc.filename)

    return (
        /*
         * h-screen + overflow-hidden = locks entire page to viewport.
         * Nothing outside the viewport will scroll.
         * Each panel manages its own overflow-y-auto independently.
         */
        <main className="h-screen flex flex-col overflow-hidden bg-slate-950">

            {/* ── Top bar (fixed height) ─────────────────────────────── */}
            <header className="shrink-0 flex items-center gap-4 px-6 py-3 border-b border-white/10 bg-slate-900/60 backdrop-blur">
                <Link href="/dashboard" className="text-slate-400 hover:text-white transition text-sm shrink-0">
                    ← Dashboard
                </Link>
                <div className="flex-1 min-w-0 flex items-center gap-2">
                    <span className="text-lg shrink-0">{icon}</span>
                    <div className="min-w-0">
                        <h1 className="font-semibold text-white truncate text-sm">{doc.name}</h1>
                        <p className="text-xs text-slate-500">
                            {label} · {doc.num_chunks} chunks · {formatBytes(doc.file_size)}
                        </p>
                    </div>
                </div>
            </header>

            {/* ── Body: two panels side-by-side ─────────────────────── */}
            {/*
             * flex-1 + overflow-hidden: body fills remaining height.
             * Each child can then use overflow-y-auto to scroll independently.
             */}
            <div className="flex flex-1 overflow-hidden divide-x divide-white/10">

                {/* ── LEFT: Preview panel ────────────────────────────── */}
                {/*
                 * overflow-y-auto here is isolated to this panel only.
                 * The right chat panel is completely unaffected.
                 */}
                <aside className="w-[300px] shrink-0 flex flex-col overflow-hidden bg-slate-900/30">

                    {/* Preview header */}
                    <div className="shrink-0 px-4 py-2.5 border-b border-white/10 flex items-center justify-between">
                        <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                            Preview
                        </h2>
                        <button
                            onClick={() => setPreviewExpanded(p => !p)}
                            className="text-xs text-brand-400 hover:text-brand-300 transition"
                        >
                            {previewExpanded ? 'Show less' : 'View more'}
                        </button>
                    </div>

                    {/* Scrollable preview body — ONLY THIS SCROLLS */}
                    <div className="flex-1 overflow-y-auto p-4">
                        {doc.preview ? (
                            <>
                                <p className="text-slate-300 text-xs leading-relaxed whitespace-pre-wrap break-words">
                                    {previewExpanded ? doc.preview : doc.preview.slice(0, 600)}
                                </p>
                                {!previewExpanded && doc.preview.length > 600 && (
                                    <button
                                        onClick={() => setPreviewExpanded(true)}
                                        className="mt-3 text-xs text-brand-400 hover:text-brand-300 transition"
                                    >
                                        ↓ View more
                                    </button>
                                )}
                                {previewExpanded && (
                                    <button
                                        onClick={() => setPreviewExpanded(false)}
                                        className="mt-3 text-xs text-slate-500 hover:text-slate-300 transition"
                                    >
                                        ↑ Show less
                                    </button>
                                )}
                                <p className="mt-4 text-xs text-slate-600 italic">
                                    Full document indexed for RAG ({doc.num_chunks} chunks)
                                </p>
                            </>
                        ) : (
                            <div className="text-slate-500 text-sm text-center pt-8">
                                <div className="text-3xl mb-2">{icon}</div>
                                <p className="text-xs">No text preview available.</p>
                                <p className="text-xs mt-1 text-slate-600">
                                    Document is indexed — ask questions below.
                                </p>
                            </div>
                        )}
                    </div>
                </aside>

                {/* ── RIGHT: Chat panel ──────────────────────────────── */}
                {/*
                 * flex flex-col + overflow-hidden: Chat component fills this section.
                 * The Chat component itself handles its own message scroll + fixed input.
                 */}
                <section className="flex-1 flex flex-col overflow-hidden">
                    <Chat documentId={docId} />
                </section>
            </div>
        </main>
    )
}
