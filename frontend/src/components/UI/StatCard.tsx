import { TrendingUp, TrendingDown, Minus } from 'lucide-react'
import type { ReactNode } from 'react'

interface StatCardProps {
  label:      string
  value:      string | number
  trend?:     number       // percentage change
  icon?:      ReactNode
  gradient?:  string
  suffix?:    string
  prefix?:    string
  loading?:   boolean
  highlight?: 'danger' | 'warning' | 'success'
}

function SkeletonStatCard() {
  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <div className="skeleton" style={{ width: 100, height: 14, borderRadius: 6 }} />
        <div className="skeleton" style={{ width: 36, height: 36, borderRadius: 10 }} />
      </div>
      <div className="skeleton" style={{ width: 120, height: 36, borderRadius: 8, marginBottom: 8 }} />
      <div className="skeleton" style={{ width: 80, height: 12, borderRadius: 6 }} />
    </div>
  )
}

export default function StatCard({
  label, value, trend, icon, gradient, suffix, prefix, loading, highlight,
}: StatCardProps) {
  if (loading) return <SkeletonStatCard />

  const borderColor = highlight === 'danger'
    ? 'rgba(239,68,68,0.3)'
    : highlight === 'warning'
    ? 'rgba(245,158,11,0.3)'
    : highlight === 'success'
    ? 'rgba(16,185,129,0.3)'
    : undefined

  const glowColor = highlight === 'danger'
    ? 'rgba(239,68,68,0.08)'
    : highlight === 'warning'
    ? 'rgba(245,158,11,0.08)'
    : highlight === 'success'
    ? 'rgba(16,185,129,0.08)'
    : undefined

  const trendPositive = (trend ?? 0) > 0
  const trendZero     = trend === 0 || trend === undefined

  return (
    <div
      className="glass-card animate-slide-up"
      style={{
        padding: 20,
        borderColor: borderColor ?? undefined,
        background: glowColor
          ? `linear-gradient(135deg, ${glowColor} 0%, rgba(255,255,255,0.02) 100%)`
          : undefined,
        cursor: 'default',
      }}
    >
      {/* Header row */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 14 }}>
        <span style={{
          fontSize: 12, fontWeight: 600,
          color: 'var(--text-muted)',
          textTransform: 'uppercase', letterSpacing: '0.06em',
        }}>
          {label}
        </span>

        {icon && (
          <div style={{
            width: 36, height: 36,
            background: gradient ?? 'var(--grad-primary)',
            borderRadius: 10,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: '0 4px 12px rgba(0,0,0,0.3)',
            flexShrink: 0,
          }}>
            {icon}
          </div>
        )}
      </div>

      {/* Value */}
      <div style={{
        fontSize: 32,
        fontWeight: 800,
        letterSpacing: '-0.03em',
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
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          {trendPositive ? (
            <TrendingUp size={13} color="var(--success)" />
          ) : (
            <TrendingDown size={13} color="var(--danger)" />
          )}
          <span style={{
            fontSize: 12, fontWeight: 600,
            color: trendPositive ? 'var(--success)' : 'var(--danger)',
          }}>
            {trendPositive ? '+' : ''}{trend.toFixed(1)}%
          </span>
          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>vs yesterday</span>
        </div>
      )}
      {trendZero && trend === 0 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <Minus size={13} color="var(--text-muted)" />
          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>No change</span>
        </div>
      )}
    </div>
  )
}
