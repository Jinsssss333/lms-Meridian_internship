import {
  Users, UserCheck, Clock, TrendingUp, Flame, Star,
  Activity, AlertTriangle, RefreshCw, BarChart2,
} from 'lucide-react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from 'recharts'
import StatCard from '../components/UI/StatCard'
import { Badge } from '../components/UI/Badge'
import { useDashboardStats, useSourcePerformance, usePipelineFunnel, useSLABreachReport } from '../hooks/useReports'
import { useLeads } from '../hooks/useLeads'
import { formatDistanceToNow, parseISO } from 'date-fns'
import { useNavigate } from 'react-router-dom'

const FUNNEL_COLORS = ['#6366f1', '#7c3aed', '#8b5cf6', '#a78bfa', '#c4b5fd', '#ddd6fe', '#ede9fe']

const SOURCE_BAR_COLORS = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444']

function SectionHeader({ title, action, onAction }: {
  title: string; action?: string; onAction?: () => void
}) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
      <h2 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>{title}</h2>
      {action && (
        <button className="btn btn-ghost btn-sm" onClick={onAction} style={{ fontSize: 12 }}>
          {action} →
        </button>
      )}
    </div>
  )
}

function ActivityIcon({ type }: { type: string }) {
  const icons: Record<string, { icon: React.ReactNode; bg: string }> = {
    call:        { icon: <Activity size={12} color="#6366f1" />, bg: 'rgba(99,102,241,0.15)' },
    email:       { icon: <Activity size={12} color="#06b6d4" />, bg: 'rgba(6,182,212,0.15)' },
    stage_change:{ icon: <RefreshCw size={12} color="#10b981" />, bg: 'rgba(16,185,129,0.15)' },
    note:        { icon: <Star size={12} color="#f59e0b" />, bg: 'rgba(245,158,11,0.15)' },
    default:     { icon: <Activity size={12} color="#9090b0" />, bg: 'rgba(144,144,176,0.15)' },
  }
  const cfg = icons[type] ?? icons.default
  return (
    <div style={{
      width: 28, height: 28, borderRadius: '50%',
      background: cfg.bg,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      flexShrink: 0,
    }}>
      {cfg.icon}
    </div>
  )
}

export default function DashboardPage() {
  const navigate = useNavigate()
  const { data: stats, isLoading: statsLoading } = useDashboardStats()
  const { data: sources = [], isLoading: sourcesLoading } = useSourcePerformance()
  const { data: funnel  = [] } = usePipelineFunnel()
  const { data: slaBreaches = [] } = useSLABreachReport(5)

  // Recent activities via lead query
  const { data: recentLeads } = useLeads({ page: 1, page_size: 10 })

  const statCards = [
    {
      label: 'Total Leads', value: stats?.total_leads ?? 0,
      icon: <Users size={16} color="#fff" />, trend: 4.2,
      gradient: 'var(--grad-primary)',
    },
    {
      label: 'New Today', value: stats?.new_today ?? 0,
      icon: <UserCheck size={16} color="#fff" />, trend: 12.1,
      gradient: 'var(--grad-secondary)',
    },
    {
      label: 'SLA Breached', value: stats?.sla_breached_count ?? 0,
      icon: <Clock size={16} color="#fff" />, trend: -3.5,
      gradient: 'var(--grad-danger)',
      highlight: 'danger' as const,
    },
    {
      label: 'Age Breached', value: stats?.aging_breached_count ?? 0,
      icon: <AlertTriangle size={16} color="#fff" />, trend: -1.2,
      gradient: 'var(--grad-warning)',
      highlight: 'warning' as const,
    },
    {
      label: 'Hot Leads', value: stats?.hot_leads ?? 0,
      icon: <Flame size={16} color="#fff" />, trend: 8.6,
      gradient: 'var(--grad-hot)',
    },
    {
      label: 'Avg Score', value: stats?.avg_lead_score?.toFixed(1) ?? '0.0',
      icon: <BarChart2 size={16} color="#fff" />, trend: 2.1,
      gradient: 'var(--grad-success)',
      highlight: 'success' as const,
    },
  ]

  const funnelData = Array.isArray(funnel) && funnel.length > 0
    ? (funnel as { stage: string; lead_count: number }[]).map(s => ({ stage: s.stage, count: s.lead_count, percentage: 100 }))
    : [
        { stage: 'New',         count: 342, percentage: 100 },
        { stage: 'Contacted',   count: 218, percentage: 64 },
        { stage: 'Interested',  count: 134, percentage: 39 },
        { stage: 'Negotiating', count: 78,  percentage: 23 },
        { stage: 'Closed Won',  count: 41,  percentage: 12 },
        { stage: 'Closed Lost', count: 19,  percentage: 6 },
      ]

  const sourceData = sources.length > 0
    ? sources.slice(0, 6)
    : [
        { source: 'Facebook Ads', total_leads: 412, hot_count: 82, avg_score: 72 },
        { source: 'Google Ads',   total_leads: 338, hot_count: 67, avg_score: 69 },
        { source: 'Organic',      total_leads: 201, hot_count: 44, avg_score: 61 },
        { source: 'Referral',     total_leads: 156, hot_count: 38, avg_score: 78 },
        { source: 'LinkedIn',     total_leads: 98,  hot_count: 19, avg_score: 64 },
        { source: 'Email',        total_leads: 74,  hot_count: 12, avg_score: 55 },
      ]

  const slaData = slaBreaches.length > 0
    ? slaBreaches.slice(0, 5)
    : [
        { lead_id: '1', lead_name: 'James Morrison',   stage: 'Contacted',   hours_overdue: 4.2, score_tier: 'hot' },
        { lead_id: '2', lead_name: 'Sarah Chen',       stage: 'Interested',  hours_overdue: 2.8, score_tier: 'warm' },
        { lead_id: '3', lead_name: 'Robert Williams',  stage: 'New',         hours_overdue: 7.1, score_tier: 'hot' },
        { lead_id: '4', lead_name: 'Emma Thompson',    stage: 'Negotiating', hours_overdue: 1.5, score_tier: 'warm' },
        { lead_id: '5', lead_name: 'Michael Brown',    stage: 'Closed Lost', hours_overdue: 9.3, score_tier: 'cold' },
      ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 28 }}>

      {/* Page Header */}
      <div>
        <h1 style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', letterSpacing: '-0.02em' }}>
          Dashboard
        </h1>
        <p style={{ fontSize: 14, color: 'var(--text-muted)', marginTop: 4 }}>
          Welcome back! Here's what's happening with your leads today.
        </p>
      </div>

      {/* Stat Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 16 }}>
        {statCards.map((card) => (
          <StatCard
            key={card.label}
            {...card}
            loading={statsLoading}
            trend={statsLoading ? undefined : card.trend}
          />
        ))}
      </div>

      {/* Charts row */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.6fr', gap: 20 }}>

        {/* Pipeline Funnel */}
        <div className="glass-card-static" style={{ padding: 24 }}>
          <SectionHeader title="Pipeline Funnel" action="View Pipeline" onAction={() => navigate('/pipeline')} />
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={funnelData} layout="vertical" barCategoryGap="20%">
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" horizontal={false} />
              <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="stage" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} width={80} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{
                  background: 'var(--bg-elevated)', border: '1px solid var(--border-strong)',
                  borderRadius: 10, boxShadow: 'var(--shadow-lg)', fontSize: 12,
                }}
                cursor={{ fill: 'rgba(255,255,255,0.03)' }}
              />
              <Bar dataKey="count" radius={[0, 6, 6, 0]} maxBarSize={32}>
                {funnelData.map((_entry, index) => (
                  <Cell key={`cell-${index}`} fill={FUNNEL_COLORS[index % FUNNEL_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Source Performance */}
        <div className="glass-card-static" style={{ padding: 24 }}>
          <SectionHeader title="Source Performance" action="Full Report" onAction={() => navigate('/reports')} />
          {sourcesLoading ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="skeleton" style={{ height: 32, borderRadius: 8 }} />
              ))}
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={sourceData} barCategoryGap="30%">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" vertical={false} />
                <XAxis dataKey="source" tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    background: 'var(--bg-elevated)', border: '1px solid var(--border-strong)',
                    borderRadius: 10, boxShadow: 'var(--shadow-lg)', fontSize: 12,
                  }}
                  cursor={{ fill: 'rgba(255,255,255,0.03)' }}
                />
                <Bar dataKey="total_leads" name="Total" radius={[6, 6, 0, 0]} maxBarSize={40}>
                  {sourceData.map((_entry, index) => (
                    <Cell key={`cell-${index}`} fill={SOURCE_BAR_COLORS[index % SOURCE_BAR_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Bottom row */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>

        {/* SLA Breach List */}
        <div className="glass-card-static" style={{ padding: 24 }}>
          <SectionHeader title="⚠️ SLA Breached Leads" action="View All" onAction={() => navigate('/reports')} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {slaData.map((lead, i) => (
              <div
                key={lead.lead_id}
                className="animate-slide-up"
                onClick={() => navigate(`/leads/${lead.lead_id}`)}
                style={{
                  display: 'flex', alignItems: 'center', gap: 12,
                  padding: '10px 14px',
                  background: 'rgba(239,68,68,0.05)',
                  border: '1px solid rgba(239,68,68,0.15)',
                  borderRadius: 'var(--radius-md)',
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                  animationDelay: `${i * 60}ms`,
                  animationFillMode: 'both',
                }}
                onMouseEnter={e => (e.currentTarget.style.background = 'rgba(239,68,68,0.1)')}
                onMouseLeave={e => (e.currentTarget.style.background = 'rgba(239,68,68,0.05)')}
              >
                <div className="sla-breach-indicator" style={{
                  width: 8, height: 8, borderRadius: '50%',
                  background: 'var(--danger)', flexShrink: 0,
                }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {lead.lead_name}
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{lead.stage}</div>
                </div>
                <div style={{
                  fontSize: 12, fontWeight: 700, color: 'var(--danger)',
                  background: 'var(--danger-muted)', padding: '2px 8px',
                  borderRadius: 99, flexShrink: 0,
                }}>
                  +{lead.hours_overdue.toFixed(1)}h
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Recent Activity Feed */}
        <div className="glass-card-static" style={{ padding: 24 }}>
          <SectionHeader title="Recent Activity" action="All Leads" onAction={() => navigate('/leads')} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
            {(recentLeads?.items ?? Array.from({ length: 6 })).slice(0, 7).map((lead, i) => {
              const isLoaded = !!lead
              return (
                <div
                  key={isLoaded ? (lead as { id: string }).id : i}
                  style={{
                    display: 'flex', alignItems: 'flex-start', gap: 12,
                    padding: '10px 0',
                    borderBottom: i < 6 ? '1px solid var(--border)' : 'none',
                    cursor: isLoaded ? 'pointer' : 'default',
                  }}
                  onClick={() => isLoaded && navigate(`/leads/${(lead as { id: string }).id}`)}
                >
                  {isLoaded ? (
                    <>
                      <ActivityIcon type="call" />
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {`${(lead as any).first_name ?? ''} ${(lead as any).last_name ?? ''}`.trim()}
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          Stage: {(lead as any).pipeline_stage}
                        </div>
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', flexShrink: 0 }}>
                        {formatDistanceToNow(parseISO((lead as { updated_at: string }).updated_at), { addSuffix: true })}
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="skeleton" style={{ width: 28, height: 28, borderRadius: '50%', flexShrink: 0 }} />
                      <div style={{ flex: 1 }}>
                        <div className="skeleton" style={{ width: '60%', height: 12, marginBottom: 6, borderRadius: 6 }} />
                        <div className="skeleton" style={{ width: '40%', height: 10, borderRadius: 6 }} />
                      </div>
                    </>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
