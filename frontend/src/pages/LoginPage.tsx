import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Eye, EyeOff, AlertCircle, ArrowRight, ArrowLeft, Mail, Lock, KeyRound } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { authApi } from '../api/auth'
import toast from 'react-hot-toast'

type Mode = 'login' | 'forgot' | 'reset'

export default function LoginPage() {
  const navigate = useNavigate()
  const { login } = useAuth()

  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [pass, setPass] = useState('')
  const [token, setToken] = useState('')
  const [showPass, setShowPass] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!email || !pass) { setError('Please fill in all fields'); return }
    setLoading(true)
    try {
      await login(email, pass)
      toast.success('Welcome back!')
      navigate('/dashboard')
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: any } } })?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Invalid credentials')
    } finally {
      setLoading(false)
    }
  }

  const handleForgot = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!email) { setError('Please enter your email'); return }
    setLoading(true)
    try {
      await authApi.forgotPassword(email)
      toast.success('Password reset email sent')
      setMode('reset')
    } catch {
      setError('Failed to request password reset')
    } finally {
      setLoading(false)
    }
  }

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!token || !pass) { setError('Please enter token and new password'); return }
    setLoading(true)
    try {
      await authApi.resetPassword(token, pass)
      toast.success('Password successfully reset')
      setMode('login')
      setPass(''); setToken('')
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: any } } })?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Failed to reset password')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100vh',
      background: 'var(--bg-base)',
      display: 'flex',
      position: 'relative',
      overflow: 'hidden',
    }}>
      {/* ── Left panel (branding) ─────────────────────────────────── */}
      <div style={{
        flex: '0 0 52%',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        padding: '52px 56px',
        position: 'relative',
        overflow: 'hidden',
      }}>
        {/* Mesh gradient background */}
        <div style={{
          position: 'absolute', inset: 0,
          background: `
            radial-gradient(ellipse 80% 60% at 20% 30%, rgba(99,102,241,0.08) 0%, transparent 60%),
            radial-gradient(ellipse 60% 50% at 80% 80%, rgba(139,92,246,0.05) 0%, transparent 60%),
            radial-gradient(ellipse 50% 40% at 50% 10%, rgba(6,182,212,0.04) 0%, transparent 60%)
          `,
          pointerEvents: 'none',
        }} />

        {/* Logo */}
        <div style={{ position: 'relative', zIndex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              width: 44, height: 44,
              background: 'var(--grad-primary)',
              borderRadius: 12,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: 'var(--shadow-glow-sm)',
            }}>
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
                <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" fill="white" strokeWidth="0"/>
              </svg>
            </div>
            <div>
              <div style={{ fontSize: 18, fontWeight: 800, color: 'var(--text-primary)', letterSpacing: '-0.02em' }}>
                Hilite LMS
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
                Lead Management System
              </div>
            </div>
          </div>
        </div>

        {/* Hero text */}
        <div style={{ position: 'relative', zIndex: 1 }}>
          <div style={{
            fontSize: 11, fontWeight: 700,
            color: 'var(--accent-primary)',
            letterSpacing: '0.12em', textTransform: 'uppercase',
            marginBottom: 16,
            display: 'flex', alignItems: 'center', gap: 8,
          }}>
            <span style={{ width: 24, height: 1, background: 'var(--accent-primary)', display: 'inline-block' }} />
            Lead Management System
          </div>
          <h1 style={{
            fontSize: 48, fontWeight: 900, lineHeight: 1.08,
            letterSpacing: '-0.04em',
            color: 'var(--text-primary)',
            marginBottom: 20,
          }}>
            Convert more<br />
            <span style={{
              background: 'var(--grad-primary)',
              WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text',
            }}>
              leads to deals
            </span>
          </h1>
          <p style={{
            fontSize: 15, color: 'var(--text-secondary)',
            lineHeight: 1.7, maxWidth: 400,
          }}>
            Full-stack LMS with real-time pipeline tracking, SLA alerts, and role-based access for every team.
          </p>

          {/* Feature pills */}
          <div style={{ display: 'flex', gap: 10, marginTop: 32, flexWrap: 'wrap' }}>
            {['Pipeline Tracking', 'SLA Alerts', 'Role-Based Access', 'Reports'].map(f => (
              <span key={f} style={{
                fontSize: 12, fontWeight: 600,
                padding: '5px 14px',
                background: 'var(--bg-input)',
                border: '1px solid var(--border)',
                borderRadius: 99,
                color: 'var(--text-secondary)',
              }}>
                {f}
              </span>
            ))}
          </div>
        </div>

        {/* Stats row */}
        <div style={{
          position: 'relative', zIndex: 1,
          display: 'flex', gap: 32,
        }}>
          {[
            { num: '98%', label: 'Uptime SLA' },
            { num: '2.4x', label: 'Conversion Rate' },
            { num: '500+', label: 'Active Users' },
          ].map(s => (
            <div key={s.label}>
              <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', letterSpacing: '-0.03em' }}>{s.num}</div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>{s.label}</div>
            </div>
          ))}
        </div>
      </div>

      {/* ── Right panel (form) ──────────────────────────────────────── */}
      <div style={{
        flex: 1,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '40px 48px',
        background: 'var(--bg-surface)',
        borderLeft: '1px solid var(--border)',
        position: 'relative',
        boxShadow: '-10px 0 30px rgba(0,0,0,0.02)',
      }}>
        <div style={{ width: '100%', maxWidth: 400 }} className="animate-fade-in">

          {/* Mode heading */}
          <div style={{ marginBottom: 36 }}>
            <h2 style={{
              fontSize: 26, fontWeight: 800, color: 'var(--text-primary)',
              letterSpacing: '-0.03em', marginBottom: 6,
            }}>
              {mode === 'login' ? 'Sign in' : mode === 'forgot' ? 'Forgot password' : 'Reset password'}
            </h2>
            <p style={{ fontSize: 14, color: 'var(--text-secondary)' }}>
              {mode === 'login'
                ? 'Enter your credentials to access your workspace'
                : mode === 'forgot'
                ? 'Enter your email to receive a reset link'
                : 'Enter the reset token and your new password'}
            </p>
          </div>

          <form onSubmit={mode === 'login' ? handleLogin : mode === 'forgot' ? handleForgot : handleReset}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>

              {(mode === 'login' || mode === 'forgot') && (
                <div>
                  <label style={{
                    display: 'block', fontSize: 11, fontWeight: 700,
                    color: 'var(--text-secondary)', textTransform: 'uppercase',
                    letterSpacing: '0.08em', marginBottom: 8,
                  }}>Email address</label>
                  <div style={{ position: 'relative' }}>
                    <Mail size={15} style={{
                      position: 'absolute', left: 14, top: '50%', transform: 'translateY(-50%)',
                      color: 'var(--text-muted)', pointerEvents: 'none',
                    }} />
                    <input
                      className="input"
                      type="email"
                      placeholder="you@company.com"
                      value={email}
                      onChange={e => { setEmail(e.target.value); setError('') }}
                      autoComplete="email"
                      autoFocus
                      style={{ height: 48, paddingLeft: 42, fontSize: 14, background: 'var(--bg-input)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                    />
                  </div>
                </div>
              )}

              {mode === 'reset' && (
                <div>
                  <label style={{
                    display: 'block', fontSize: 11, fontWeight: 700,
                    color: 'var(--text-secondary)', textTransform: 'uppercase',
                    letterSpacing: '0.08em', marginBottom: 8,
                  }}>Reset Token</label>
                  <div style={{ position: 'relative' }}>
                    <KeyRound size={15} style={{
                      position: 'absolute', left: 14, top: '50%', transform: 'translateY(-50%)',
                      color: 'var(--text-muted)', pointerEvents: 'none',
                    }} />
                    <input
                      className="input"
                      type="text"
                      placeholder="Enter reset token"
                      value={token}
                      onChange={e => { setToken(e.target.value); setError('') }}
                      autoFocus
                      style={{ height: 48, paddingLeft: 42, fontSize: 14, background: 'var(--bg-input)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                    />
                  </div>
                </div>
              )}

              {(mode === 'login' || mode === 'reset') && (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                    <label style={{
                      fontSize: 11, fontWeight: 700,
                      color: 'var(--text-secondary)', textTransform: 'uppercase',
                      letterSpacing: '0.08em',
                    }}>
                      {mode === 'reset' ? 'New Password' : 'Password'}
                    </label>
                    {mode === 'login' && (
                      <button
                        type="button"
                        onClick={() => setMode('forgot')}
                        style={{
                          background: 'none', border: 'none',
                          color: 'var(--accent-primary)', fontSize: 12,
                          cursor: 'pointer', fontWeight: 600,
                        }}
                      >
                        Forgot password?
                      </button>
                    )}
                  </div>
                  <div style={{ position: 'relative' }}>
                    <Lock size={15} style={{
                      position: 'absolute', left: 14, top: '50%', transform: 'translateY(-50%)',
                      color: 'var(--text-muted)', pointerEvents: 'none',
                    }} />
                    <input
                      className="input"
                      type={showPass ? 'text' : 'password'}
                      placeholder="••••••••"
                      value={pass}
                      onChange={e => { setPass(e.target.value); setError('') }}
                      style={{ height: 48, paddingLeft: 42, paddingRight: 46, fontSize: 14, background: 'var(--bg-input)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPass(v => !v)}
                      style={{
                        position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)',
                        background: 'none', border: 'none', cursor: 'pointer',
                        color: 'var(--text-muted)', display: 'flex', alignItems: 'center',
                        transition: 'color 0.15s',
                      }}
                      onMouseEnter={e => (e.currentTarget.style.color = 'var(--text-primary)')}
                      onMouseLeave={e => (e.currentTarget.style.color = 'var(--text-muted)')}
                    >
                      {showPass ? <EyeOff size={15} /> : <Eye size={15} />}
                    </button>
                  </div>
                </div>
              )}

              {/* Error */}
              {error && (
                <div className="animate-slide-down" style={{
                  display: 'flex', alignItems: 'center', gap: 10,
                  padding: '11px 14px',
                  background: 'var(--danger-muted)',
                  border: '1px solid rgba(239,68,68,0.25)',
                  borderRadius: 10,
                }}>
                  <AlertCircle size={14} color="var(--danger)" style={{ flexShrink: 0 }} />
                  <span style={{ fontSize: 13, color: 'var(--danger)' }}>{error}</span>
                </div>
              )}

              {/* Submit */}
              <button
                type="submit"
                disabled={loading}
                style={{
                  marginTop: 8,
                  height: 48, fontSize: 15, fontWeight: 700,
                  background: loading ? 'rgba(99,102,241,0.5)' : 'var(--grad-primary)',
                  color: '#fff', border: 'none', borderRadius: 12,
                  cursor: loading ? 'not-allowed' : 'pointer',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
                  boxShadow: loading ? 'none' : 'var(--shadow-glow-sm)',
                  transition: 'all 0.2s',
                  letterSpacing: '-0.01em',
                }}
                onMouseEnter={e => {
                  if (!loading) (e.currentTarget.style.filter = 'brightness(1.1)')
                }}
                onMouseLeave={e => {
                  (e.currentTarget.style.filter = 'none')
                }}
              >
                {loading ? (
                  <div className="spinner" style={{ width: 18, height: 18, borderWidth: 2 }} />
                ) : (
                  <>
                    {mode === 'login' ? 'Sign in' : mode === 'forgot' ? 'Send Reset Link' : 'Reset Password'}
                    <ArrowRight size={16} />
                  </>
                )}
              </button>

              {mode !== 'login' && (
                <button
                  type="button"
                  onClick={() => { setMode('login'); setError('') }}
                  style={{
                    height: 44, fontSize: 14, fontWeight: 600,
                    background: 'var(--bg-input)',
                    color: 'var(--text-secondary)',
                    border: '1px solid var(--border)',
                    borderRadius: 12, cursor: 'pointer',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                    transition: 'all 0.15s',
                  }}
                  onMouseEnter={e => {
                    (e.currentTarget.style.background = 'var(--border)')
                    ;(e.currentTarget.style.color = 'var(--text-primary)')
                  }}
                  onMouseLeave={e => {
                    (e.currentTarget.style.background = 'var(--bg-input)')
                    ;(e.currentTarget.style.color = 'var(--text-secondary)')
                  }}
                >
                  <ArrowLeft size={15} /> Back to Sign in
                </button>
              )}
            </div>
          </form>

          {/* Footer note */}
          <p style={{
            marginTop: 28, textAlign: 'center',
            fontSize: 12, color: 'var(--text-muted)',
          }}>
            Protected by enterprise-grade encryption
          </p>
        </div>
      </div>
    </div>
  )
}
