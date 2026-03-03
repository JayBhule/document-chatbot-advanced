'use client'
import { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { login } from '@/lib/api'

const MAX_ATTEMPTS = 3
const COOLDOWN_SECS = 60

export default function LoginPage() {
    const router = useRouter()

    // ── Form fields ──────────────────────────────────────────────────
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [busy, setBusy] = useState(false)

    // ── Toast ────────────────────────────────────────────────────────
    const [toast, setToast] = useState<{
        kind: 'warn' | 'error' | 'lock'
        msg: string
        show: boolean
    }>({ kind: 'error', msg: '', show: false })

    // Timer stored in a ref so it persists across renders
    const autoCloseTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

    const showToast = (kind: 'warn' | 'error' | 'lock', msg: string, ms = 0) => {
        // Always cancel any previous auto-close
        if (autoCloseTimer.current) {
            clearTimeout(autoCloseTimer.current)
            autoCloseTimer.current = null
        }
        setToast({ kind, msg, show: true })
        if (ms > 0) {
            autoCloseTimer.current = setTimeout(
                () => setToast(t => ({ ...t, show: false })),
                ms
            )
        }
    }

    const hideToast = () => {
        if (autoCloseTimer.current) {
            clearTimeout(autoCloseTimer.current)
            autoCloseTimer.current = null
        }
        setToast(t => ({ ...t, show: false }))
    }

    // ── Attempts & cooldown ──────────────────────────────────────────
    const [attempts, setAttempts] = useState(0)
    const [cooldown, setCooldown] = useState(0)   // seconds left in lockout

    // Tick-down: each time `cooldown` changes, schedule one more tick
    useEffect(() => {
        if (cooldown <= 0) return
        const t = setTimeout(() => {
            setCooldown(prev => {
                const next = prev - 1
                if (next <= 0) {
                    setAttempts(0)                               // reset strikes
                    setToast(tt => ({ ...tt, show: false }))     // close lock toast
                }
                return next
            })
        }, 1000)
        return () => clearTimeout(t)
    }, [cooldown])

    // ── Shake card on error ──────────────────────────────────────────
    const [shaking, setShaking] = useState(false)
    const shake = () => {
        setShaking(true)
        setTimeout(() => setShaking(false), 500)
    }

    // ── Submit ───────────────────────────────────────────────────────
    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault()
        if (cooldown > 0 || busy) return

        setBusy(true)
        hideToast()

        try {
            const res = await login(email, password)
            localStorage.setItem('access_token', res.access_token)
            router.push('/dashboard')

        } catch (err: any) {
            const status: number = err?.response?.status ?? 0
            shake()

            if (status === 404) {
                // ─ Email not registered ─────────────────────────────────
                // Email and password fields BOTH stay untouched
                showToast('warn',
                    `No account found for "${email}". Please register first.`,
                    0        // no auto-dismiss — stays until user clicks ×
                )

            } else if (status === 401) {
                // ─ Wrong password ───────────────────────────────────────
                // Do NOT clear password — same as email-not-found which keeps all fields.
                // Clearing setPassword('') caused a render race that made the toast vanish instantly.
                const newAttempts = attempts + 1
                const attemptsLeft = MAX_ATTEMPTS - newAttempts

                if (attemptsLeft <= 0) {
                    // Strike 3 → lock out for 60 s, THEN clear password
                    setAttempts(newAttempts)
                    setPassword('')
                    setCooldown(COOLDOWN_SECS)
                    showToast('lock',
                        `Too many failed attempts. Wait ${COOLDOWN_SECS} seconds before trying again.`,
                        0        // no auto-close; stays until countdown ends
                    )
                } else {
                    setAttempts(newAttempts)
                    showToast('error',
                        `Incorrect password — ${attemptsLeft} attempt${attemptsLeft !== 1 ? 's' : ''} left before 60-second lockout.`,
                        0        // no auto-dismiss — stays until user clicks ×
                    )
                }

            } else {
                setPassword('')
                showToast('error',
                    err?.response?.data?.detail ?? 'Something went wrong. Please try again.',
                    12_000
                )
            }
        } finally {
            setBusy(false)
        }
    }

    const locked = cooldown > 0

    // ── Toast visual config ──────────────────────────────────────────
    const STYLE = {
        warn: { icon: '✉️', head: 'Email not found', hcls: 'text-amber-200', bcls: 'bg-amber-500/10 border-amber-500/40' },
        error: { icon: '🔒', head: 'Incorrect password', hcls: 'text-red-200', bcls: 'bg-red-500/10   border-red-500/40' },
        lock: { icon: '🚫', head: 'Account temporarily locked', hcls: 'text-red-300', bcls: 'bg-red-800/15 border-red-600/40' },
    }
    const s = STYLE[toast.kind]

    return (
        <main className="min-h-screen flex items-center justify-center px-4 relative overflow-hidden">
            {/* Ambient glows */}
            <div className="absolute inset-0 pointer-events-none">
                <div className="absolute bottom-[-20%] left-[-10%] w-[500px] h-[500px] bg-indigo-800/20 rounded-full blur-3xl" />
                <div className="absolute top-[-10%] right-[-10%] w-[400px] h-[400px] bg-brand-900/20 rounded-full blur-3xl" />
            </div>

            {/* ── Toast popup (top-centre, slides in) ─────────────────── */}
            <div className={`
          fixed top-5 left-1/2 -translate-x-1/2 z-50 w-full max-w-sm px-4
          transition-all duration-300 ease-out pointer-events-none
          ${toast.show ? 'opacity-100 translate-y-0' : 'opacity-0 -translate-y-5'}
        `}>
                <div className={`pointer-events-auto flex items-start gap-3 rounded-2xl border px-4 py-4
            shadow-2xl shadow-black/60 backdrop-blur-sm ${s.bcls}`}>
                    <span className="text-xl shrink-0 mt-0.5">{s.icon}</span>
                    <div className="flex-1 min-w-0">
                        <p className={`font-semibold text-sm ${s.hcls}`}>{s.head}</p>
                        <p className="text-slate-300 text-xs mt-1 leading-relaxed">{toast.msg}</p>

                        {/* Cooldown bar (only shown when locked) */}
                        {toast.kind === 'lock' && locked && (
                            <div className="mt-3 space-y-1">
                                <div className="flex justify-between text-xs">
                                    <span className="text-slate-500">Cooldown</span>
                                    <span className="font-mono text-red-400">{cooldown}s</span>
                                </div>
                                <div className="h-1.5 w-full rounded-full bg-white/10 overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-red-600 to-orange-400 transition-all duration-1000"
                                        style={{ width: `${(cooldown / COOLDOWN_SECS) * 100}%` }}
                                    />
                                </div>
                            </div>
                        )}

                        {toast.kind === 'warn' && (
                            <Link href="/register"
                                className="inline-block mt-2 text-xs text-brand-400 hover:text-brand-300 font-medium underline underline-offset-2">
                                Create an account →
                            </Link>
                        )}
                    </div>

                    {/* Dismiss button — hidden during lockout */}
                    {toast.kind !== 'lock' && (
                        <button onClick={hideToast}
                            className="text-slate-600 hover:text-slate-300 transition text-xl leading-none shrink-0 -mt-0.5"
                            aria-label="Dismiss">
                            ×
                        </button>
                    )}
                </div>
            </div>

            {/* ── Login card ──────────────────────────────────────────── */}
            <div className="relative z-10 w-full max-w-md">
                <div className="card" style={shaking ? { animation: 'shake 0.45s ease-in-out' } : undefined}>
                    <div className="text-center mb-8">
                        <h1 className="text-2xl font-bold text-white mb-1">Welcome Back</h1>
                        <p className="text-slate-400 text-sm">Sign in to your Knowledge Assistant</p>
                    </div>

                    <form onSubmit={handleSubmit} className="space-y-4">
                        {/* Email — this field is NEVER cleared on wrong password */}
                        <div>
                            <label className="label">Email Address</label>
                            <input
                                id="login-email"
                                type="email"
                                className={`input transition-colors duration-200 ${toast.kind === 'warn' && toast.show ? 'border-amber-500/50' : ''
                                    }`}
                                placeholder="you@example.com"
                                value={email}
                                onChange={e => {
                                    setEmail(e.target.value)
                                    if (toast.kind === 'warn') hideToast()
                                }}
                                autoComplete="email"
                                disabled={locked}
                                required
                            />
                        </div>

                        {/* Password */}
                        <div>
                            <div className="flex items-center justify-between mb-1">
                                <label className="label !mb-0">Password</label>
                                {attempts > 0 && !locked && (
                                    <span className="text-xs text-red-400">
                                        {MAX_ATTEMPTS - attempts} {MAX_ATTEMPTS - attempts === 1 ? 'attempt' : 'attempts'} left
                                    </span>
                                )}
                            </div>
                            <input
                                id="login-password"
                                type="password"
                                className={`input transition-colors duration-200 ${toast.kind === 'error' && toast.show ? 'border-red-500/50' : ''
                                    } ${locked ? 'opacity-50 cursor-not-allowed' : ''}`}
                                placeholder={locked ? `Locked — ${cooldown}s remaining` : 'Your password'}
                                value={password}
                                onChange={e => {
                                    setPassword(e.target.value)
                                }}
                                autoComplete="current-password"
                                disabled={locked}
                                required
                            />
                        </div>

                        <button
                            id="login-submit"
                            type="submit"
                            disabled={busy || locked}
                            className={`btn-primary w-full justify-center py-3 ${locked ? 'opacity-50 cursor-not-allowed' : ''}`}
                        >
                            {locked ? `🔒 Locked (${cooldown}s)` :
                                busy ? (
                                    <span className="flex items-center justify-center gap-2">
                                        <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                        Signing in…
                                    </span>
                                ) : 'Sign In'}
                        </button>
                    </form>

                    <p className="text-center text-sm text-slate-400 mt-6">
                        Don&apos;t have an account?{' '}
                        <Link href="/register" className="text-brand-400 hover:text-brand-300 font-medium">Register</Link>
                    </p>
                </div>
            </div>

            <style jsx global>{`
        @keyframes shake {
          0%,100% { transform: translateX(0);    }
          18%     { transform: translateX(-7px); }
          36%     { transform: translateX(7px);  }
          54%     { transform: translateX(-4px); }
          72%     { transform: translateX(4px);  }
          90%     { transform: translateX(-2px); }
        }
      `}</style>
        </main>
    )
}
