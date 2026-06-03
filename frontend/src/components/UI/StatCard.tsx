import { TrendingUp, TrendingDown, Minus } from 'lucide-react'
import type { ReactNode } from 'react'

interface StatCardProps {
  label:      string
  value:      string | number
  trend?:     number
  icon?:      ReactNode
  gradient?:  string
  suffix?:    string
  prefix?:    string
  loading?:   boolean
  highlight?: 'danger' | 'warning' | 'success'
}

function SkeletonStatCard() {
  return (
    <div style={{
      background: 'rgba(0,0,0,0.03)',
      border: '1px solid rgba(0,0,0,0.06)',
      borderRadius: 16,
      padding: 20,
      position: 'relative',
      overflow: 'hidden',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <div className="skeleton" style={{ width: 90, height: 12, borderRadius: 6 }} />
        <div className="skeleton" style={{ width: 36, height: 36, borderRadius: 10 }} />
      </div>
      <div className="skeleton" style={{ width: 110, height: 38, borderRadius: 8, marginBottom: 10 }} />
      <div className="skeleton" style={{ width: 70, height: 11, borderRadius: 6 }} />
    </div>
  )
}

export default function StatCard({
  label, value, trend, icon, gradient, suffix, prefix, loading, highlight,
}: StatCardProps) {
  if (loading) return <SkeletonStatCard />

  const trendPositive = (trend ?? 0) > 0
  const trendZero     = trend === 0 || trend === undefined

  const accentColor =
    highlight === 'danger'  ? '#ef4444' :
    highlight === 'warning' ? '#f59e0b' :
    highlight === 'success' ? '#10b981' :
    '#6366f1'

  const borderColor = highlight ? `${accentColor}40` : 'rgba(0,0,0,0.07)'
  const glowBg = highlight ? `radial-gradient(ellipse at top right, ${accentColor}0a 0%, transparent 70%)` : 'none'

  return (
    <div style={{
      background: 'rgba(0,0,0,0.035)',
      backdropFilter: 'blur(20px)',
      border: `1px solid ${borderColor}`,
      borderRadius: 16,
      padding: 20,
      position: 'relative',
      overflow: 'hidden',
      transition: 'all 0.25s ease',
      cursor: 'default',
    }}
    onMouseEnter={e => {
      (e.currentTarget as HTMLDivElement).style.transform = 'translateY(-2px)'
      ;(e.currentTarget as HTMLDivElement).style.boxShadow = `0 8px 32px rgba(0,0,0,0.4), 0 0 0 1px ${borderColor}`
    }}
    onMouseLeave={e => {
      (e.currentTarget as HTMLDivElement).style.transform = 'translateY(0)'
      ;(e.currentTarget as HTMLDivElement).style.boxShadow = 'none'
    }}
    >
      {/* Glow layer */}
      {highlight && (
        <div style={{
          position: 'absolute', inset: 0,
          background: glowBg,
          pointerEvents: 'none',
        }} />
      )}

      {/* Left accent bar */}
      <div style={{
        position: 'absolute', left: 0, top: '20%', bottom: '20%',
        width: 3, borderRadius: '0 3px 3px 0',
        background: gradient ?? `linear-gradient(180deg, ${accentColor}, ${accentColor}60)`,
        opacity: 0.8,
      }} />

      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
        <span style={{
          fontSize: 11, fontWeight: 700,
          color: 'var(--text-muted)',
          textTransform: 'uppercase', letterSpacing: '0.08em',
        }}>
          {label}
        </span>

        {icon && (
          <div style={{
            width: 34, height: 34,
            background: gradient ?? 'var(--grad-primary)',
            borderRadius: 9,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: `0 4px 14px rgba(0,0,0,0.35)`,
            flexShrink: 0,
          }}>
            {icon}
          </div>
        )}
      </div>

      {/* Value */}
      <div style={{
        fontSize: 34,
        fontWeight: 800,
        letterSpacing: '-0.04em',
        background: gradient ?? 'var(--grad-primary)',
        WebkitBackgroundClip: 'text',
        WebkitTextFillColor: 'transparent',
        backgroundClip: 'text',
        lineHeight: 1,
        marginBottom: 10,
      }}>
        {prefix}{typeof value === 'number' ? value.toLocaleString() : value}{suffix}
      </div>

      {/* Trend */}
      {!trendZero && trend !== undefined && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
          <span style={{
            display: 'inline-flex', alignItems: 'center', gap: 3,
            padding: '2px 7px',
            borderRadius: 99,
            fontSize: 11, fontWeight: 700,
            background: trendPositive ? 'rgba(16,185,129,0.12)' : 'rgba(239,68,68,0.12)',
            color: trendPositive ? 'var(--success)' : 'var(--danger)',
          }}>
            {trendPositive
              ? <TrendingUp size={11} />
              : <TrendingDown size={11} />}
            {trendPositive ? '+' : ''}{trend.toFixed(1)}%
          </span>
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>vs yesterday</span>
        </div>
      )}
      {trendZero && trend === 0 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <Minus size={11} color="var(--text-muted)" />
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>No change</span>
        </div>
      )}
    </div>
  )
}
