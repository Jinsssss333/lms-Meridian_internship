import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Zap, Eye, EyeOff, AlertCircle, ArrowRight } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import toast from 'react-hot-toast'

export default function LoginPage() {
  const navigate          = useNavigate()
  const { login }         = useAuth()
  const [email, setEmail] = useState('')
  const [pass, setPass]   = useState('')
  const [showPass, setShowPass] = useState(false)
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!email || !pass) { setError('Please fill in all fields'); return }
    setLoading(true)
    try {
      await login(email, pass)
      toast.success('Welcome back!')
      navigate('/dashboard')
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: any } } })
        ?.response?.data?.detail
      const msg = typeof detail === 'string' 
        ? detail 
        : Array.isArray(detail) 
          ? detail[0]?.msg ?? 'Invalid credentials'
          : 'Invalid credentials'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100vh',
      background: 'var(--bg-base)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      position: 'relative',
      overflow: 'hidden',
    }}>
      {/* Animated background orbs */}
      <div style={{
        position: 'absolute', top: '-20%', left: '-10%',
        width: 600, height: 600,
        background: 'radial-gradient(circle, rgba(99,102,241,0.15) 0%, transparent 70%)',
        borderRadius: '50%',
        animation: 'orb 12s ease-in-out infinite',
        pointerEvents: 'none',
      }} />
      <div style={{
        position: 'absolute', bottom: '-20%', right: '-10%',
        width: 500, height: 500,
        background: 'radial-gradient(circle, rgba(139,92,246,0.12) 0%, transparent 70%)',
        borderRadius: '50%',
        animation: 'orb 16s ease-in-out infinite reverse',
        pointerEvents: 'none',
      }} />
      <div style={{
        position: 'absolute', top: '40%', right: '20%',
        width: 300, height: 300,
        background: 'radial-gradient(circle, rgba(6,182,212,0.08) 0%, transparent 70%)',
        borderRadius: '50%',
        animation: 'orb 20s ease-in-out infinite 4s',
        pointerEvents: 'none',
      }} />

      {/* Grid pattern overlay */}
      <div style={{
        position: 'absolute', inset: 0,
        backgroundImage: `
          linear-gradient(rgba(255,255,255,0.02) 1px, transparent 1px),
          linear-gradient(90deg, rgba(255,255,255,0.02) 1px, transparent 1px)
        `,
        backgroundSize: '60px 60px',
        pointerEvents: 'none',
      }} />

      {/* Login card */}
      <div className="animate-scale-in" style={{
        width: '100%', maxWidth: 440,
        margin: '0 24px',
        background: 'rgba(15,15,26,0.8)',
        backdropFilter: 'blur(40px)',
        border: '1px solid var(--border-strong)',
        borderRadius: 24,
        boxShadow: '0 32px 80px rgba(0,0,0,0.8), 0 0 0 1px rgba(255,255,255,0.05)',
        overflow: 'hidden',
      }}>
        {/* Top gradient stripe */}
        <div style={{
          height: 3,
          background: 'var(--grad-primary)',
        }} />

        <div style={{ padding: '40px 40px 36px' }}>
          {/* Logo */}
          <div style={{ textAlign: 'center', marginBottom: 32 }}>
            <div style={{
              width: 56, height: 56,
              background: 'var(--grad-primary)',
              borderRadius: 16,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              margin: '0 auto 16px',
              boxShadow: '0 0 32px rgba(99,102,241,0.5)',
            }}>
              <Zap size={26} color="#fff" />
            </div>
            <h1 style={{
              fontSize: 24, fontWeight: 800, letterSpacing: '-0.03em',
              background: 'var(--grad-primary)',
              WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text',
              marginBottom: 6,
            }}>
              LeadPulse CRM
            </h1>
            <p style={{ fontSize: 14, color: 'var(--text-muted)' }}>
              Sign in to your workspace
            </p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>

              {/* Email */}
              <div className="form-group">
                <label className="label">Email address</label>
                <input
                  className="input"
                  type="email"
                  placeholder="you@company.com"
                  value={email}
                  onChange={e => { setEmail(e.target.value); setError('') }}
                  autoComplete="email"
                  autoFocus
                  style={{ height: 46 }}
                />
              </div>

              {/* Password */}
              <div className="form-group">
                <label className="label">Password</label>
                <div style={{ position: 'relative' }}>
                  <input
                    className="input"
                    type={showPass ? 'text' : 'password'}
                    placeholder="••••••••"
                    value={pass}
                    onChange={e => { setPass(e.target.value); setError('') }}
                    autoComplete="current-password"
                    style={{ height: 46, paddingRight: 44 }}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPass(v => !v)}
                    style={{
                      position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)',
                      background: 'none', border: 'none', cursor: 'pointer',
                      color: 'var(--text-muted)', display: 'flex', alignItems: 'center',
                    }}
                  >
                    {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              {/* Error */}
              {error && (
                <div className="animate-slide-down" style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  padding: '10px 14px',
                  background: 'var(--danger-muted)',
                  border: '1px solid rgba(239,68,68,0.25)',
                  borderRadius: 'var(--radius-md)',
                }}>
                  <AlertCircle size={14} color="var(--danger)" style={{ flexShrink: 0 }} />
                  <span style={{ fontSize: 13, color: 'var(--danger)' }}>{error}</span>
                </div>
              )}

              {/* Submit */}
              <button
                type="submit"
                className="btn btn-primary btn-lg"
                disabled={loading}
                style={{
                  marginTop: 4, height: 46,
                  fontSize: 15, fontWeight: 600,
                }}
              >
                {loading ? (
                  <div className="spinner" style={{ width: 18, height: 18, borderWidth: 2 }} />
                ) : (
                  <>Sign in <ArrowRight size={16} /></>
                )}
              </button>
            </div>
            <div className="demo-credentials text-center mt-6">
              Demo: 
              <button 
                type="button"
                className="badge" 
                onClick={() => {
                  setEmail('arjun.mehta@company.com')
                  setPass('SalesHead@2026!')
                }}
              >
                arjun.mehta@company.com
              </button> 
              / 
              <button
                type="button" 
                className="badge"
                onClick={() => {
                  setEmail('arjun.mehta@company.com')
                  setPass('SalesHead@2026!')
                }}
              >
                SalesHead@2026!
              </button>
            </div>
          </form>

          {/* Demo hint */}
          <div style={{
            marginTop: 24, padding: '12px 14px',
            background: 'rgba(99,102,241,0.06)',
            border: '1px solid rgba(99,102,241,0.15)',
            borderRadius: 'var(--radius-md)',
          }}>
            <p style={{ fontSize: 12, color: 'var(--text-muted)', textAlign: 'center' }}>
              Demo: <code>admin@lms.io</code> / <code>admin123</code>
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
