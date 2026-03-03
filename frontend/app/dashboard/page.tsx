'use client'
import { useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { listDocuments, uploadDocument, deleteDocument, type DocumentListItem } from '@/lib/api'

function formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatDate(d: string) {
    return new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export default function DashboardPage() {
    const router = useRouter()
    const fileRef = useRef<HTMLInputElement>(null)
    const [docs, setDocs] = useState<DocumentListItem[]>([])
    const [loading, setLoading] = useState(true)
    const [uploading, setUploading] = useState(false)
    const [uploadProgress, setUploadProgress] = useState(0)
    const [error, setError] = useState('')

    const load = async () => {
        try {
            const data = await listDocuments()
            setDocs(data)
        } catch {
            router.push('/login')
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0]
        if (!file) return
        setUploading(true)
        setError('')
        // Simulate progress
        const interval = setInterval(() => setUploadProgress((p) => Math.min(p + 10, 90)), 200)
        try {
            await uploadDocument(file)
            clearInterval(interval)
            setUploadProgress(100)
            setTimeout(() => setUploadProgress(0), 600)
            await load()
        } catch (err: any) {
            setError(err?.response?.data?.detail || 'Upload failed')
        } finally {
            setUploading(false)
            if (fileRef.current) fileRef.current.value = ''
        }
    }

    const handleDelete = async (id: number) => {
        if (!confirm('Delete this document and all its vectors?')) return
        await deleteDocument(id)
        setDocs((prev) => prev.filter((d) => d.id !== id))
    }

    return (
        <main className="min-h-screen px-4 py-8 max-w-5xl mx-auto">
            {/* Header */}
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="text-3xl font-bold text-white">My Documents</h1>
                    <p className="text-slate-400 text-sm mt-1">Upload and manage your knowledge base</p>
                </div>
                <div className="flex gap-3">
                    <button
                        className="btn-primary"
                        onClick={() => fileRef.current?.click()}
                        disabled={uploading}
                    >
                        {uploading ? 'Uploading…' : '+ Upload'}
                    </button>
                    <button
                        className="btn-ghost"
                        onClick={() => { localStorage.removeItem('access_token'); router.push('/login') }}
                    >
                        Sign Out
                    </button>
                </div>
                <input
                    ref={fileRef}
                    type="file"
                    accept=".pdf,.docx,.doc,.xlsx,.xls,.pptx,.ppt,.csv,.txt,.md,.rtf,.epub,.html,.htm,.png,.jpg,.jpeg,.gif,.bmp,.webp,.tiff,.tif"
                    className="hidden"
                    onChange={handleUpload}
                />
            </div>

            {/* Upload progress bar */}
            {uploadProgress > 0 && (
                <div className="mb-4 h-1.5 bg-white/10 rounded-full overflow-hidden">
                    <div
                        className="h-full bg-gradient-to-r from-brand-500 to-indigo-400 transition-all duration-200"
                        style={{ width: `${uploadProgress}%` }}
                    />
                </div>
            )}

            {error && (
                <div className="mb-4 text-red-400 text-sm bg-red-500/10 border border-red-500/20 rounded-lg px-4 py-3">
                    {error}
                </div>
            )}

            {/* Documents grid */}
            {loading ? (
                <div className="text-slate-400 text-center py-20">Loading documents…</div>
            ) : docs.length === 0 ? (
                <div className="text-center py-20">
                    <div className="text-5xl mb-4">📭</div>
                    <p className="text-slate-400">No documents yet. Upload your first one!</p>
                </div>
            ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {docs.map((doc) => (
                        <div key={doc.id} className="card hover:bg-white/10 transition-all duration-200 group">
                            <div className="flex items-start justify-between mb-3">
                                <span className="text-2xl">📄</span>
                                <button
                                    onClick={() => handleDelete(doc.id)}
                                    className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-red-400 text-xs transition-all"
                                >
                                    Delete
                                </button>
                            </div>
                            <h3 className="font-semibold text-white truncate mb-1">{doc.name}</h3>
                            <p className="text-xs text-slate-500 truncate mb-3">{doc.filename}</p>
                            <div className="flex items-center gap-3 text-xs text-slate-400 mb-4">
                                <span>{doc.num_chunks} chunks</span>
                                <span>·</span>
                                <span>{formatBytes(doc.file_size)}</span>
                                <span>·</span>
                                <span>{formatDate(doc.created_at)}</span>
                            </div>
                            <Link href={`/doc/${doc.id}`} className="btn-primary w-full justify-center text-xs py-2">
                                Open Chat →
                            </Link>
                        </div>
                    ))}
                </div>
            )}
        </main>
    )
}
