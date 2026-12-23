import { useState } from 'react'
import { Loader2, Lock, Mail } from 'lucide-react'
import type { SupabaseClient } from '@supabase/supabase-js'

interface AuthGateProps {
  supabase: SupabaseClient
}

export function AuthGate({ supabase }: AuthGateProps) {
  const [mode, setMode] = useState<'signin' | 'signup'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [googleBusy, setGoogleBusy] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [infoMsg, setInfoMsg] = useState<string | null>(null)

  async function handleEmailSubmit(e: React.FormEvent) {
    e.preventDefault()
    const cleanEmail = email.trim()
    if (!cleanEmail || !password) {
      setErrorMsg('Enter both email and password.')
      return
    }

    setBusy(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      if (mode === 'signin') {
        const { error } = await supabase.auth.signInWithPassword({
          email: cleanEmail,
          password,
        })
        if (error) throw error
      } else {
        const { data, error } = await supabase.auth.signUp({
          email: cleanEmail,
          password,
          options: {
            emailRedirectTo: window.location.origin,
          },
        })
        if (error) throw error
        if (!data.session) {
          setInfoMsg('Account created. Check your email inbox to confirm before signing in.')
        }
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleGoogleSignIn() {
    setGoogleBusy(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo: window.location.origin,
        },
      })
      if (error) throw error
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not start Google sign-in.')
      setGoogleBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-[radial-gradient(circle_at_top_left,var(--theme-bg-glow),var(--theme-bg-start)_35%,var(--theme-bg-mid)_70%,var(--theme-bg-end))] px-4 py-8 text-[var(--theme-ink)]">
      <div className="w-full max-w-[400px] rounded-[22px] border border-[var(--theme-panel-border)] bg-[var(--theme-panel-bg)] p-6 shadow-[var(--theme-panel-shadow)] backdrop-blur-xl sm:p-7">
        <div className="mb-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-[var(--theme-badge-bg)] px-2.5 py-1 text-[11px] font-medium text-[var(--theme-accent-mid)] ring-1 ring-inset ring-[var(--theme-badge-border)]/45">
            Gist
          </div>
          <h1 className="mt-3 text-[22px] font-semibold tracking-tight text-[var(--theme-ink)]">
            {mode === 'signin' ? 'Sign in to Gist' : 'Create your Gist account'}
          </h1>
          <p className="mt-1 text-[13px] leading-relaxed text-[var(--theme-ink-muted)]">
            Sync your college groups, schedule, and background updates across sessions.
          </p>
        </div>

        <button
          type="button"
          onClick={handleGoogleSignIn}
          disabled={googleBusy || busy}
          className="ui-control ui-btn-tonal flex w-full items-center justify-center gap-2.5 px-4 text-[13.5px] font-medium"
        >
          {googleBusy ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
              <path
                fill="#4285F4"
                d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
              />
              <path
                fill="#34A853"
                d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
              />
              <path
                fill="#FBBC05"
                d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
              />
              <path
                fill="#EA4335"
                d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
              />
            </svg>
          )}
          <span>Continue with Google</span>
        </button>

        <div className="my-5 flex items-center gap-3 text-[11.5px] text-[var(--theme-ink-subtle)]">
          <div className="h-px flex-1 bg-[var(--theme-border-subtle)]" />
          <span>or email</span>
          <div className="h-px flex-1 bg-[var(--theme-border-subtle)]" />
        </div>

        <form onSubmit={handleEmailSubmit} className="space-y-3">
          <div>
            <label
              htmlFor="auth-email"
              className="mb-1.5 block text-[12px] font-medium text-[var(--theme-ink-body)]"
            >
              Email
            </label>
            <div className="relative">
              <Mail
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--theme-ink-subtle)]"
                aria-hidden="true"
              />
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@university.edu"
                className="ui-control w-full bg-[var(--theme-surface-elevated)] pl-9 pr-3 text-[13.5px] text-[var(--theme-ink)] placeholder:text-[var(--theme-ink-subtle)] focus:outline-none focus:ring-2 focus:ring-[var(--theme-accent-ring)]"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="auth-password"
              className="mb-1.5 block text-[12px] font-medium text-[var(--theme-ink-body)]"
            >
              Password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--theme-ink-subtle)]"
                aria-hidden="true"
              />
              <input
                id="auth-password"
                type="password"
                autoComplete={mode === 'signin' ? 'current-password' : 'new-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="ui-control w-full bg-[var(--theme-surface-elevated)] pl-9 pr-3 text-[13.5px] text-[var(--theme-ink)] placeholder:text-[var(--theme-ink-subtle)] focus:outline-none focus:ring-2 focus:ring-[var(--theme-accent-ring)]"
              />
            </div>
          </div>

          {errorMsg && (
            <p className="rounded-xl bg-[var(--theme-danger-bg)] px-3 py-2 text-[12.5px] font-medium text-[var(--theme-danger-ink)]">
              {errorMsg}
            </p>
          )}
          {infoMsg && (
            <p className="rounded-xl bg-[var(--theme-today-bg)] px-3 py-2 text-[12.5px] font-medium text-[var(--theme-today-ink)]">
              {infoMsg}
            </p>
          )}

          <button
            type="submit"
            disabled={busy || googleBusy}
            className="ui-control ui-btn-primary mt-1 flex w-full items-center justify-center gap-2 px-4 text-[13.5px] font-semibold"
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
            <span>{mode === 'signin' ? 'Sign in' : 'Create account'}</span>
          </button>
        </form>

        <div className="mt-4 text-center text-[12.5px] text-[var(--theme-ink-muted)]">
          {mode === 'signin' ? (
            <>
              New here?{' '}
              <button
                type="button"
                onClick={() => {
                  setMode('signup')
                  setErrorMsg(null)
                  setInfoMsg(null)
                }}
                className="font-medium text-[var(--theme-accent-mid)] underline-offset-2 hover:underline cursor-pointer"
              >
                Create an account
              </button>
            </>
          ) : (
            <>
              Already have an account?{' '}
              <button
                type="button"
                onClick={() => {
                  setMode('signin')
                  setErrorMsg(null)
                  setInfoMsg(null)
                }}
                className="font-medium text-[var(--theme-accent-mid)] underline-offset-2 hover:underline cursor-pointer"
              >
                Sign in
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
