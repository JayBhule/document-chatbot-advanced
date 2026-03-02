'use client'
import Link from 'next/link'

export default function Home() {
    return (
        <main className="relative min-h-screen flex flex-col items-center justify-center px-4 overflow-hidden">
            {/* Gradient blobs */}
            <div className="absolute inset-0 pointer-events-none">
                <div className="absolute top-[-10%] left-[-10%] w-[600px] h-[600px] bg-brand-600/20 rounded-full blur-3xl" />
                <div className="absolute bottom-[-10%] right-[-10%] w-[500px] h-[500px] bg-indigo-800/20 rounded-full blur-3xl" />
            </div>

            <div className="relative z-10 text-center max-w-3xl mx-auto">
                <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full text-xs font-semibold text-brand-400 border border-brand-400/30 bg-brand-400/10 mb-8 animate-pulse">
                    ✦ Powered by Google Gemini + Qdrant
                </div>

                <h1 className="text-5xl sm:text-6xl font-bold leading-tight mb-6 bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent">
                    AI Knowledge<br />Assistant
                </h1>

                <p className="text-lg text-slate-400 mb-10 max-w-xl mx-auto leading-relaxed">
                    Upload your documents. Ask questions. Get instant, cited answers powered by
                    Retrieval-Augmented Generation.
                </p>

                <div className="flex flex-col sm:flex-row gap-4 justify-center">
                    <Link href="/register" className="btn-primary text-base px-8 py-3">
                        Get Started Free
                    </Link>
                    <Link href="/login" className="btn-ghost text-base px-8 py-3">
                        Sign In
                    </Link>
                </div>

                {/* Feature cards */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-16">
                    {[
                        { icon: '📄', title: 'Upload Anything', desc: 'PDF, DOCX, TXT — all supported' },
                        { icon: '🧠', title: 'Smart RAG', desc: 'Gemini + Qdrant for precise answers' },
                        { icon: '⚡', title: 'Streaming Responses', desc: 'Real-time token streaming' },
                    ].map((f) => (
                        <div key={f.title} className="glass p-5 text-left hover:bg-white/10 transition-all duration-200">
                            <div className="text-2xl mb-3">{f.icon}</div>
                            <div className="font-semibold text-slate-100 mb-1">{f.title}</div>
                            <div className="text-sm text-slate-400">{f.desc}</div>
                        </div>
                    ))}
                </div>
            </div>
        </main>
    )
}
