import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
    title: 'AI Knowledge Assistant',
    description: 'Upload documents and ask AI-powered questions with source citations.',
}

export default function RootLayout({
    children,
}: {
    children: React.ReactNode
}) {
    return (
        <html lang="en">
            <body className="min-h-screen bg-slate-950 antialiased">{children}</body>
        </html>
    )
}
