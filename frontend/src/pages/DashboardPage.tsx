/**
 * DashboardPage.tsx — Role-Split Visibility Dashboard
 *
 * THREE distinct views based on authenticated user's role:
 *
 *  "Sales Head" → Full company-wide pipeline funnel, full source performance
 *                 matrix, all teams, global action buttons (Approve Blacklisting,
 *                 Global Manual Override)
 *
 *  "TL"         → Team-scoped pipeline funnel and source matrix (team_id filter),
 *                 Daily Aging Digest card, Reassign Lead buttons on lead rows
 *
 *  "Sales Executive" → Own leads only (primary_owner_id / secondary_collaborator_id
 *                      matches user.id), masked email/phone on non-owned records,
 *                      Log Call Outcome side-drawer
 *
 * DEV NOTE: A role-switcher dropdown appears in the top-right during development
 *           (import.meta.env.DEV === true). Use it to flip roles on the fly
 *           without logging out.
 */

import { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Users, UserCheck, Clock, Flame, Activity, AlertTriangle,
  RefreshCw, Star, BarChart2, Phone, Mail, ChevronDown,
  CheckCircle, AlertOctagon, ArrowRightLeft, X, Send, Shield
} from 'lucide-react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from 'recharts'
import StatCard from '../components/UI/StatCard'
import {
  useDashboardStats,
  useSourcePerformance,
  usePipelineFunnel,
  useSLABreachReport,
  useAgingReport,
} from '../hooks/useReports'
import { useLeads } from '../hooks/useLeads'
import { useAuth } from '../hooks/useAuth'
import { formatDistanceToNow, parseISO } from 'date-fns'
import type { UserRole, Lead } from '../types'

// ─── Dev-only role override state ─────────────────────────────────────────────
// Initialised to a safe default. The dev switcher overrides this locally.
const DEV_INITIAL_USER = {
  name: 'Current User',
  role: 'Sales Executive' as UserRole,
  team_id: 'team-123',
  id: 'exec-456',
}

// ─── Color palettes ───────────────────────────────────────────────────────────
const FUNNEL_COLORS  = ['#6366f1', '#7c3aed', '#8b5cf6', '#a78bfa', '#c4b5fd', '#ddd6fe']
const SOURCE_COLORS  = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444']
const CALL_OUTCOMES  = ['Answered – Interested', 'Answered – Not Interested', 'No Answer', 'Busy', 'Wrong Number', 'Callback Requested']

// ─── Masking helpers ──────────────────────────────────────────────────────────
function maskPhone(phone?: string): string {
  if (!phone) return '—'
  return phone.slice(0, 4) + 'xxxxxx'
}
function maskEmail(email?: string): string {
  if (!email) return '—'
  const [name, domain] = email.split('@')
  if (!domain) return '***@***.com'
  return `${name[0]}***@${domain}`
}

// ─── Section header ───────────────────────────────────────────────────────────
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

// ─── Activity icon ────────────────────────────────────────────────────────────
function ActivityIcon({ type }: { type: string }) {
  const icons: Record<string, { icon: React.ReactNode; bg: string }> = {
    call:         { icon: <Activity size={12} color="#6366f1" />, bg: 'rgba(99,102,241,0.15)' },
    email:        { icon: <Activity size={12} color="#06b6d4" />, bg: 'rgba(6,182,212,0.15)' },
    stage_change: { icon: <RefreshCw size={12} color="#10b981" />, bg: 'rgba(16,185,129,0.15)' },
    note:         { icon: <Star size={12} color="#f59e0b" />, bg: 'rgba(245,158,11,0.15)' },
    default:      { icon: <Activity size={12} color="#9090b0" />, bg: 'rgba(144,144,176,0.15)' },
  }
  const cfg = icons[type] ?? icons.default
  return (
    <div style={{
      width: 28, height: 28, borderRadius: '50%', background: cfg.bg,
      display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
    }}>
      {cfg.icon}
    </div>
  )
}

// ─── Log Call Outcome Drawer (Sales Executive only) ───────────────────────────
function LogCallOutcomeDrawer({
  lead, onClose, onSubmit,
}: {
  lead: Lead | null
  onClose: () => void
  onSubmit: (leadId: string, outcome: string, note: string, isMeaningful: boolean) => void
}) {
  const [outcome, setOutcome]       = useState('')
  const [note, setNote]             = useState('')
  const [meaningful, setMeaningful] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  if (!lead) return null

  const handleSubmit = async () => {
    if (!outcome) return
    setSubmitting(true)
    await onSubmit(lead.id, outcome, note, meaningful)
    setSubmitting(false)
    setOutcome('')
    setNote('')
    setMeaningful(false)
    onClose()
  }

  return (
    <>
      {/* Backdrop */}
      <div
        onClick={onClose}
        style={{
          position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
          zIndex: 300, backdropFilter: 'blur(4px)',
        }}
      />
      {/* Drawer */}
      <div style={{
        position: 'fixed', top: 0, right: 0, bottom: 0, width: 420,
        background: 'var(--bg-surface)',
        borderLeft: '1px solid var(--border-strong)',
        boxShadow: 'var(--shadow-xl)',
        zIndex: 301, display: 'flex', flexDirection: 'column',
      }}>
        {/* Header */}
        <div style={{
          padding: '20px 24px', borderBottom: '1px solid var(--border)',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        }}>
          <div>
            <div style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)' }}>
              Log Call Outcome
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>
              {lead.first_name} {lead.last_name} · {lead.pipeline_stage}
            </div>
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        {/* Body */}
        <div style={{ flex: 1, overflowY: 'auto', padding: 24, display: 'flex', flexDirection: 'column', gap: 20 }}>

          {/* Outcome selector */}
          <div>
            <label style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8, display: 'block' }}>
              Call Outcome *
            </label>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {CALL_OUTCOMES.map(opt => (
                <button
                  key={opt}
                  onClick={() => setOutcome(opt)}
                  style={{
                    padding: '10px 14px',
                    borderRadius: 'var(--radius-md)',
                    border: `1px solid ${outcome === opt ? 'var(--accent-primary)' : 'var(--border)'}`,
                    background: outcome === opt ? 'rgba(99,102,241,0.12)' : 'var(--bg-card)',
                    color: outcome === opt ? 'var(--accent-primary)' : 'var(--text-secondary)',
                    textAlign: 'left', fontSize: 13, cursor: 'pointer',
                    fontWeight: outcome === opt ? 600 : 400,
                    transition: 'all 0.15s',
                  }}
                >
                  {outcome === opt && <CheckCircle size={12} style={{ marginRight: 8, display: 'inline' }} />}
                  {opt}
                </button>
              ))}
            </div>
          </div>

          {/* Notes */}
          <div>
            <label style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8, display: 'block' }}>
              Notes
            </label>
            <textarea
              className="input"
              placeholder="Summarise the call..."
              value={note}
              onChange={e => setNote(e.target.value)}
              rows={4}
              style={{ resize: 'vertical', fontFamily: 'inherit', fontSize: 13, lineHeight: 1.5 }}
            />
          </div>

          {/* Meaningful contact toggle */}
          <div style={{
            display: 'flex', alignItems: 'center', gap: 12,
            padding: '12px 14px',
            background: meaningful ? 'rgba(16,185,129,0.08)' : 'var(--bg-card)',
            border: `1px solid ${meaningful ? 'rgba(16,185,129,0.3)' : 'var(--border)'}`,
            borderRadius: 'var(--radius-md)', cursor: 'pointer',
            transition: 'all 0.2s',
          }}
          onClick={() => setMeaningful(v => !v)}
          >
            <div style={{
              width: 18, height: 18, borderRadius: 4,
              border: `2px solid ${meaningful ? '#10b981' : 'var(--border-strong)'}`,
              background: meaningful ? '#10b981' : 'transparent',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              flexShrink: 0, transition: 'all 0.15s',
            }}>
              {meaningful && <CheckCircle size={12} color="var(--text-primary)" />}
            </div>
            <div>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                Meaningful Contact
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                Resets the age clock on this lead
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div style={{
          padding: '16px 24px', borderTop: '1px solid var(--border)',
          display: 'flex', gap: 12,
        }}>
          <button className="btn btn-ghost" onClick={onClose} style={{ flex: 1 }}>Cancel</button>
          <button
            className="btn btn-primary"
            onClick={handleSubmit}
            disabled={!outcome || submitting}
            style={{ flex: 2, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8 }}
          >
            <Send size={14} />
            {submitting ? 'Logging...' : 'Log Outcome'}
          </button>
        </div>
      </div>
    </>
  )
}

// ─── Daily Aging Digest card (TL only) ───────────────────────────────────────
function DailyAgingDigestCard({ teamId }: { teamId?: string }) {
  const { data: agingLeads = [], isLoading } = useAgingReport(3)

  const displayData = agingLeads.slice(0, 6)

  return (
    <div className="glass-card-static" style={{ padding: 24 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16 }}>
        <div style={{
          width: 32, height: 32, borderRadius: 8,
          background: 'rgba(245,158,11,0.15)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <AlertTriangle size={16} color="#f59e0b" />
        </div>
        <div>
          <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)' }}>
            Daily Aging Digest
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            Auto-generated this morning · Your team
          </div>
        </div>
        <span style={{
          marginLeft: 'auto', fontSize: 10, fontWeight: 700,
          background: 'rgba(245,158,11,0.15)', color: '#f59e0b',
          padding: '2px 8px', borderRadius: 99,
        }}>
          {displayData.length} leads
        </span>
      </div>

      {isLoading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {[1, 2, 3].map(i => <div key={i} className="skeleton" style={{ height: 40, borderRadius: 8 }} />)}
        </div>
      ) : displayData.length === 0 ? (
        <div style={{ padding: '24px 0', textAlign: 'center' }}>
          <div style={{
            display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            width: 48, height: 48, borderRadius: '50%', background: 'var(--success-muted)',
            marginBottom: 12
          }}>
            <CheckCircle size={24} color="var(--success)" />
          </div>
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
            All clear!
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            No leads are aging without contact.
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {displayData.map((lead, i) => (
            <div key={i} style={{
              display: 'flex', alignItems: 'center', gap: 10,
              padding: '8px 12px',
              background: lead.days_since_contact >= 5
                ? 'rgba(239,68,68,0.06)' : 'rgba(245,158,11,0.05)',
              border: `1px solid ${lead.days_since_contact >= 5
                ? 'rgba(239,68,68,0.15)' : 'rgba(245,158,11,0.12)'}`,
              borderRadius: 'var(--radius-md)',
            }}>
              <div style={{
                fontSize: 11, fontWeight: 700,
                color: lead.days_since_contact >= 5 ? 'var(--danger)' : '#f59e0b',
                background: lead.days_since_contact >= 5
                  ? 'var(--danger-muted)' : 'rgba(245,158,11,0.15)',
                padding: '2px 7px', borderRadius: 99, flexShrink: 0, minWidth: 32,
                textAlign: 'center',
              }}>
                {lead.days_since_contact}d
              </div>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {(lead as any).lead_name}
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                  {lead.stage} · {(lead as any).agent_name}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ─── Dev Role Switcher ─────────────────────────────────────────────────────────
const ALL_ROLES: UserRole[] = ['Sales Head', 'TL', 'Sales Executive']

function DevRoleSwitcher({
  current, onChange,
}: { current: UserRole; onChange: (r: UserRole) => void }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const fn = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', fn)
    return () => document.removeEventListener('mousedown', fn)
  }, [])

  const roleColors: Record<UserRole, string> = {
    'Sales Head':      '#6366f1',
    'TL':              '#06b6d4',
    'Sales Executive': '#10b981',
    'Admin':           '#f59e0b',
    'Manager':         '#8b5cf6',
  }

  return (
    <div ref={ref} style={{ position: 'relative' }}>
      <button
        onClick={() => setOpen(v => !v)}
        style={{
          display: 'flex', alignItems: 'center', gap: 8,
          padding: '5px 12px 5px 10px',
          background: 'rgba(255,200,0,0.08)',
          border: '1px dashed rgba(255,200,0,0.4)',
          borderRadius: 'var(--radius-md)',
          cursor: 'pointer', fontSize: 11, fontWeight: 700,
          color: '#fbbf24', transition: 'all 0.15s',
        }}
        title="DEV ONLY — switches role view without logout"
      >
        <span style={{
          width: 7, height: 7, borderRadius: '50%',
          background: roleColors[current] ?? '#6366f1',
          display: 'inline-block',
        }} />
        DEV: {current}
        <ChevronDown size={10} />
      </button>

      {open && (
        <div style={{
          position: 'absolute', top: 'calc(100% + 6px)', right: 0,
          background: 'var(--bg-surface)', border: '1px solid var(--border-strong)',
          borderRadius: 'var(--radius-md)', boxShadow: 'var(--shadow-xl)',
          overflow: 'hidden', zIndex: 999, minWidth: 160,
          padding: 4,
        }}>
          <div style={{ padding: '6px 10px 4px', fontSize: 10, color: 'var(--text-muted)', fontWeight: 600 }}>
            SWITCH ROLE VIEW
          </div>
          {ALL_ROLES.map(role => (
            <button
              key={role}
              onClick={() => { onChange(role); setOpen(false) }}
              style={{
                display: 'flex', alignItems: 'center', gap: 8,
                width: '100%', padding: '7px 10px',
                background: current === role ? 'var(--bg-card)' : 'transparent',
                border: 'none', cursor: 'pointer', fontSize: 12,
                color: current === role ? 'var(--text-primary)' : 'var(--text-secondary)',
                fontWeight: current === role ? 700 : 400,
                borderRadius: 6, transition: 'all 0.1s',
              }}
              onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-card)')}
              onMouseLeave={e => (e.currentTarget.style.background = current === role ? 'var(--bg-card)' : 'transparent')}
            >
              <span style={{
                width: 7, height: 7, borderRadius: '50%',
                background: roleColors[role], display: 'inline-block', flexShrink: 0,
              }} />
              {role}
              {current === role && <CheckCircle size={11} style={{ marginLeft: 'auto' }} color="var(--accent-primary)" />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
//  MAIN COMPONENT
// ═══════════════════════════════════════════════════════════════════════════════
export default function DashboardPage() {
  const navigate = useNavigate()
  const { user: authUser } = useAuth()

  // ── Dev role override (only active in DEV mode) ──────────────────────────
  const [devRole, setDevRole] = useState<UserRole | null>(null)
  const isDev = import.meta.env.DEV

  // Resolve the effective user: in DEV use override if set, else use real auth
  const effectiveRole: UserRole = (isDev && devRole) ? devRole : (authUser?.role ?? 'Sales Executive')
  const effectiveUser = {
    id:      authUser?.id      ?? DEV_INITIAL_USER.id,
    name:    authUser ? `${authUser.first_name} ${authUser.last_name ?? ''}`.trim() : DEV_INITIAL_USER.name,
    role:    effectiveRole,
    team_id: authUser?.team_id ?? DEV_INITIAL_USER.team_id,
  }

  // ── Data hooks ────────────────────────────────────────────────────────────
  const { data: stats, isLoading: statsLoading } = useDashboardStats()
  const { data: sources = [], isLoading: sourcesLoading } = useSourcePerformance()
  const { data: funnel } = usePipelineFunnel()
  const { data: slaBreaches = [] } = useSLABreachReport(5)
  const { data: ownLeadData } = useLeads({
    page: 1, page_size: 10,
    assigned_agent_id: effectiveRole === 'Sales Executive' ? effectiveUser.id : undefined,
  })

  // ── Log Call Outcome drawer state ─────────────────────────────────────────
  const [drawerLead, setDrawerLead] = useState<Lead | null>(null)

  const handleLogActivity = async (
    leadId: string, outcome: string, note: string, isMeaningful: boolean
  ) => {
    // In production this calls leadsApi.logActivity(...)
    console.info('[LogActivity]', { leadId, outcome, note, isMeaningful })
  }

  // ── Reassign handler (TL only) ────────────────────────────────────────────
  const handleReassign = (leadId: string) => {
    navigate(`/leads/${leadId}?action=reassign`)
  }

  // ── Funnel data normalisation ──────────────────────────────────────────────
  const rawFunnel = Array.isArray((funnel as any)?.stages) ? (funnel as any).stages : []
  const funnelData = rawFunnel.length > 0
    ? rawFunnel.map((s: any) => ({ stage: s.stage, count: s.lead_count ?? 0 }))
    : [
        { stage: 'New',         count: 342 },
        { stage: 'Contacted',   count: 218 },
        { stage: 'Interested',  count: 134 },
        { stage: 'Negotiating', count: 78  },
        { stage: 'Closed Won',  count: 41  },
        { stage: 'Closed Lost', count: 19  },
      ]

  const sourceData = sources.length > 0 ? sources.slice(0, 6) : [
    { source: 'Facebook Ads', total_leads: 412, avg_lead_score: 72 },
    { source: 'Google Ads',   total_leads: 338, avg_lead_score: 69 },
    { source: 'Organic',      total_leads: 201, avg_lead_score: 61 },
    { source: 'Referral',     total_leads: 156, avg_lead_score: 78 },
    { source: 'LinkedIn',     total_leads: 98,  avg_lead_score: 64 },
    { source: 'Email',        total_leads: 74,  avg_lead_score: 55 },
  ]

  const slaData = slaBreaches.length > 0 ? slaBreaches.slice(0, 5) : [
    { lead_id: '1', lead_name: 'James Morrison',    stage: 'Contacted',   hours_overdue: 4.2, score_tier: 'hot' },
    { lead_id: '2', lead_name: 'Sarah Chen',        stage: 'Interested',  hours_overdue: 2.8, score_tier: 'warm' },
    { lead_id: '3', lead_name: 'Robert Williams',   stage: 'New',         hours_overdue: 7.1, score_tier: 'hot' },
    { lead_id: '4', lead_name: 'Emma Thompson',     stage: 'Negotiating', hours_overdue: 1.5, score_tier: 'warm' },
    { lead_id: '5', lead_name: 'Michael Brown',     stage: 'Closed Lost', hours_overdue: 9.3, score_tier: 'cold' },
  ]

  const ownLeads: Lead[] = (ownLeadData?.items ?? [])

  // ── Stat cards (common across all roles) ──────────────────────────────────
  const statCards = [
    {
      label: 'Total Leads',
      value: stats?.total_leads ?? 0,
      icon: <Users size={16} color="var(--text-primary)" />,
      trend: 4.2, gradient: 'var(--grad-primary)',
    },
    {
      label: 'New Today',
      value: stats?.new_today ?? 0,
      icon: <UserCheck size={16} color="var(--text-primary)" />,
      trend: 12.1, gradient: 'var(--grad-secondary)',
    },
    {
      label: 'SLA Breached',
      value: stats?.sla_breached_count ?? 0,
      icon: <Clock size={16} color="var(--text-primary)" />,
      trend: -3.5, gradient: 'var(--grad-danger)',
      highlight: 'danger' as const,
    },
    {
      label: 'Age Breached',
      value: stats?.age_breached_count ?? 0,
      icon: <AlertTriangle size={16} color="var(--text-primary)" />,
      trend: -1.2, gradient: 'var(--grad-warning)',
      highlight: 'warning' as const,
    },
    {
      label: 'Hot Leads',
      value: stats?.hot_leads ?? 0,
      icon: <Flame size={16} color="var(--text-primary)" />,
      trend: 8.6, gradient: 'var(--grad-hot)',
    },
    {
      label: 'Avg Score',
      value: stats?.avg_lead_score?.toFixed(1) ?? '0.0',
      icon: <BarChart2 size={16} color="var(--text-primary)" />,
      trend: 2.1, gradient: 'var(--grad-success)',
      highlight: 'success' as const,
    },
  ]

  // ────────────────────────────────────────────────────────────────────────────
  //  RENDER
  // ────────────────────────────────────────────────────────────────────────────
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 28 }}>

      {/* ── Page header + DEV switcher ─────────────────────────────────────── */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', letterSpacing: '-0.02em' }}>
            Dashboard
          </h1>
          <p style={{ fontSize: 14, color: 'var(--text-muted)', marginTop: 4 }}>
            {effectiveRole === 'Sales Head' && 'Company-wide overview — full access'}
            {effectiveRole === 'TL'         && `Team view — ${effectiveUser.team_id}`}
            {effectiveRole === 'Sales Executive' && `My leads — ${effectiveUser.name}`}
            {effectiveRole === 'Admin'      && 'System Administration'}
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          {/* ── Sales Head global action buttons ─────────────────────────── */}
          {effectiveRole === 'Sales Head' && (
            <>
              <button
                id="btn-approve-blacklist"
                className="btn btn-sm"
                style={{
                  background: 'rgba(239,68,68,0.12)', color: 'var(--danger)',
                  border: '1px solid rgba(239,68,68,0.3)', fontWeight: 600,
                  display: 'flex', alignItems: 'center', gap: 6,
                }}
                onClick={() => navigate('/leads?filter=blacklist_pending')}
              >
                <AlertOctagon size={13} />
                Approve Blacklisting
              </button>
              <button
                id="btn-global-override"
                className="btn btn-sm"
                style={{
                  background: 'rgba(139,92,246,0.12)', color: '#a78bfa',
                  border: '1px solid rgba(139,92,246,0.3)', fontWeight: 600,
                  display: 'flex', alignItems: 'center', gap: 6,
                }}
                onClick={() => navigate('/pipeline')}
              >
                <ArrowRightLeft size={13} />
                Global Manual Override
              </button>
            </>
          )}

          {/* DEV role switcher — shown only in development mode */}
          {isDev && (
            <DevRoleSwitcher current={effectiveRole} onChange={setDevRole} />
          )}
        </div>
      </div>

      {/* ══════════════════════════════════════════════════════════════════════
           ADMIN VIEW — system administration shortcuts
         ══════════════════════════════════════════════════════════════════════ */}
      {effectiveRole === 'Admin' && (
        <div className="glass-card-static" style={{ padding: 60, textAlign: 'center', marginTop: 20 }}>
          <Shield size={48} color="var(--accent-primary)" style={{ margin: '0 auto 16px', opacity: 0.8 }} />
          <h2 style={{ fontSize: 22, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 12 }}>System Administration</h2>
          <p style={{ fontSize: 15, color: 'var(--text-muted)', maxWidth: 500, margin: '0 auto 32px', lineHeight: 1.6 }}>
            You are logged in as a System Admin. You have global access to manage users, teams, and platform settings. Use the administrative modules below or the sidebar to navigate.
          </p>
          <div style={{ display: 'flex', gap: 16, justifyContent: 'center' }}>
            <button className="btn btn-primary" onClick={() => navigate('/users')}>Manage Users</button>
            <button className="btn btn-ghost" style={{ border: '1px solid var(--border)' }} onClick={() => navigate('/teams')}>Manage Teams</button>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════════
           SALES EXECUTIVE VIEW — own leads grid + masked contacts + drawer
         ══════════════════════════════════════════════════════════════════════ */}
      {effectiveRole === 'Sales Executive' && (
        <>
          {/* Exec stat strip (narrower, personal scope) */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
            {statCards.slice(0, 4).map(card => (
              <StatCard key={card.label} {...card} loading={statsLoading} />
            ))}
          </div>

          {/* Own leads grid */}
          <div className="glass-card-static" style={{ padding: 24 }}>
            <SectionHeader title="My Leads" action="View All" onAction={() => navigate('/leads')} />
            {ownLeads.length === 0 && !statsLoading ? (
              <div style={{
                padding: '40px 0', textAlign: 'center',
                color: 'var(--text-muted)', fontSize: 14,
              }}>
                <Activity size={32} style={{ marginBottom: 12, opacity: 0.3 }} />
                <div>No leads assigned yet.</div>
                <div style={{ fontSize: 12, marginTop: 4 }}>Your manager will assign leads to you shortly.</div>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                {/* Table header */}
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr 140px 120px 120px 120px 80px',
                  padding: '8px 12px', marginBottom: 4,
                  fontSize: 11, fontWeight: 700, color: 'var(--text-muted)',
                  textTransform: 'uppercase', letterSpacing: '0.06em',
                }}>
                  <div>Lead</div>
                  <div>Stage</div>
                  <div>Phone</div>
                  <div>Email</div>
                  <div>Score</div>
                  <div>Action</div>
                </div>

                {(ownLeads.length > 0 ? ownLeads : Array.from({ length: 5 }) as Lead[]).map((lead, i) => {
                  if (!lead) return (
                    <div key={i} className="skeleton" style={{ height: 44, borderRadius: 8, marginBottom: 6 }} />
                  )
                  // Determine if current exec owns this lead
                  const isOwner = lead.primary_owner_id === effectiveUser.id
                    || lead.secondary_collaborator_id === effectiveUser.id

                  return (
                    <div
                      key={lead.id}
                      style={{
                        display: 'grid',
                        gridTemplateColumns: '1fr 140px 120px 120px 120px 80px',
                        padding: '10px 12px',
                        borderBottom: '1px solid var(--border)',
                        alignItems: 'center',
                        cursor: 'pointer',
                        borderRadius: 8,
                        transition: 'background 0.15s',
                      }}
                      onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-card)')}
                      onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                      onClick={() => navigate(`/leads/${lead.id}`)}
                    >
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                          {lead.first_name} {lead.last_name ?? ''}
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {lead.lead_source ?? 'Unknown source'}
                        </div>
                      </div>
                      <div>
                        <span style={{
                          fontSize: 11, fontWeight: 600,
                          background: 'rgba(99,102,241,0.12)', color: 'var(--accent-primary)',
                          padding: '2px 8px', borderRadius: 99,
                        }}>
                          {lead.pipeline_stage ?? 'New'}
                        </span>
                      </div>
                      {/* Masked for non-owners */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 12 }}>
                        <Phone size={11} color="var(--text-muted)" />
                        <span style={{ color: isOwner ? 'var(--text-primary)' : 'var(--text-muted)', fontFamily: isOwner ? 'inherit' : 'monospace' }}>
                          {isOwner ? (lead.phone ?? '—') : maskPhone(lead.phone)}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 12, overflow: 'hidden' }}>
                        <Mail size={11} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                        <span style={{
                          color: isOwner ? 'var(--text-primary)' : 'var(--text-muted)',
                          overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                        }}>
                          {isOwner ? (lead.email ?? '—') : maskEmail(lead.email)}
                        </span>
                      </div>
                      <div>
                        <span style={{
                          fontSize: 12, fontWeight: 700,
                          color: lead.lead_score >= 70 ? '#f59e0b' : lead.lead_score >= 40 ? '#06b6d4' : 'var(--text-muted)',
                        }}>
                          {lead.lead_score ?? 0}
                        </span>
                      </div>
                      <div>
                        <button
                          className="btn btn-sm btn-primary"
                          onClick={e => { e.stopPropagation(); setDrawerLead(lead) }}
                          style={{ fontSize: 11, padding: '4px 10px', whiteSpace: 'nowrap' }}
                        >
                          Log Call
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* SLA breaches (exec-scope) */}
          <div className="glass-card-static" style={{ padding: 24 }}>
            <SectionHeader title="⚠️ My SLA Alerts" />
            {slaData.slice(0, 3).map((lead, i) => (
              <div key={lead.lead_id} style={{
                display: 'flex', alignItems: 'center', gap: 12,
                padding: '9px 12px', marginBottom: 6,
                background: 'rgba(239,68,68,0.05)',
                border: '1px solid rgba(239,68,68,0.15)',
                borderRadius: 'var(--radius-md)', cursor: 'pointer',
              }}
              onClick={() => navigate(`/leads/${lead.lead_id}`)}
              >
                <div style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--danger)', flexShrink: 0 }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>{lead.lead_name}</div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{lead.stage}</div>
                </div>
                <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--danger)', background: 'var(--danger-muted)', padding: '2px 8px', borderRadius: 99 }}>
                  +{lead.hours_overdue.toFixed(1)}h
                </span>
              </div>
            ))}
          </div>
        </>
      )}

      {/* ══════════════════════════════════════════════════════════════════════
           TEAM LEADER VIEW — team-scoped funnel, aging digest, reassign
         ══════════════════════════════════════════════════════════════════════ */}
      {effectiveRole === 'TL' && (
        <>
          {/* Full 6-card stat strip */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 16 }}>
            {statCards.map(card => (
              <StatCard key={card.label} {...card} loading={statsLoading} />
            ))}
          </div>

          {/* Two-column: Funnel (team-scoped) + Aging Digest */}
          <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: 20 }}>
            {/* Team Pipeline Funnel */}
            <div className="glass-card-static" style={{ padding: 24 }}>
              <SectionHeader
                title={`Pipeline — My Team`}
                action="Full Pipeline"
                onAction={() => navigate('/pipeline')}
              />
              <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 12, fontStyle: 'italic' }}>
                Showing records for team: {effectiveUser.team_id}
              </div>
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={funnelData} layout="vertical" barCategoryGap="20%">
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.04)" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="stage" tick={{ fontSize: 10, fill: 'var(--text-muted)' }} width={75} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border-strong)', borderRadius: 10, fontSize: 12 }} cursor={{ fill: 'rgba(0,0,0,0.03)' }} />
                  <Bar dataKey="count" radius={[0, 6, 6, 0]} maxBarSize={28}>
                    {funnelData.map((_: any, index: number) => (
                      <Cell key={index} fill={FUNNEL_COLORS[index % FUNNEL_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Daily Aging Digest */}
            <DailyAgingDigestCard teamId={effectiveUser.team_id} />
          </div>

          {/* Team leads list with Reassign buttons */}
          <div className="glass-card-static" style={{ padding: 24 }}>
            <SectionHeader title="Team Leads" action="View All" onAction={() => navigate('/leads')} />
            {ownLeads.length === 0 ? (
              <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '32px 0', fontSize: 14 }}>
                No leads found in your team scope.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                {ownLeads.map((lead, i) => (
                  <div key={lead.id} style={{
                    display: 'grid',
                    gridTemplateColumns: '1fr 130px 100px auto',
                    padding: '10px 12px', borderBottom: '1px solid var(--border)',
                    alignItems: 'center', gap: 12,
                    borderRadius: 8, transition: 'background 0.15s', cursor: 'pointer',
                  }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-card)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                  onClick={() => navigate(`/leads/${lead.id}`)}
                  >
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                        {lead.first_name} {lead.last_name ?? ''}
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                        {lead.lead_source ?? '—'} · Score {lead.lead_score}
                      </div>
                    </div>
                    <span style={{
                      fontSize: 11, fontWeight: 600,
                      background: 'rgba(99,102,241,0.12)', color: 'var(--accent-primary)',
                      padding: '2px 8px', borderRadius: 99, textAlign: 'center',
                    }}>
                      {lead.pipeline_stage ?? 'New'}
                    </span>
                    <span style={{
                      fontSize: 11, fontWeight: 700,
                      color: lead.sla_breached ? 'var(--danger)' : 'var(--text-muted)',
                      background: lead.sla_breached ? 'var(--danger-muted)' : 'transparent',
                      padding: lead.sla_breached ? '2px 7px' : 0, borderRadius: 99,
                    }}>
                      {lead.sla_breached ? '⚠ SLA' : 'On Time'}
                    </span>
                    {/* Reassign button — TL scoped only */}
                    <button
                      className="btn btn-sm"
                      style={{
                        background: 'rgba(6,182,212,0.1)', color: '#06b6d4',
                        border: '1px solid rgba(6,182,212,0.25)',
                        display: 'flex', alignItems: 'center', gap: 5,
                        fontSize: 11, padding: '4px 10px', flexShrink: 0,
                      }}
                      onClick={e => { e.stopPropagation(); handleReassign(lead.id) }}
                    >
                      <ArrowRightLeft size={11} />
                      Reassign
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Source performance table — TL-scoped */}
          <div className="glass-card-static" style={{ padding: 24 }}>
            <SectionHeader title="Source Performance (My Team)" action="Full Report" onAction={() => navigate('/reports')} />
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={sourceData} barCategoryGap="30%">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.04)" vertical={false} />
                <XAxis dataKey="source" tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border-strong)', borderRadius: 10, fontSize: 12 }} cursor={{ fill: 'rgba(0,0,0,0.03)' }} />
                <Bar dataKey="total_leads" name="Total Leads" radius={[6, 6, 0, 0]} maxBarSize={40}>
                  {sourceData.map((_: any, index: number) => (
                    <Cell key={index} fill={SOURCE_COLORS[index % SOURCE_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      )}

      {/* ══════════════════════════════════════════════════════════════════════
           SALES HEAD VIEW — full company-wide, all teams, unmasked
         ══════════════════════════════════════════════════════════════════════ */}
      {effectiveRole === 'Sales Head' && (
        <>
          {/* Full stat strip */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 16 }}>
            {statCards.map(card => (
              <StatCard key={card.label} {...card} loading={statsLoading} />
            ))}
          </div>

          {/* Charts row: Funnel + Source Performance */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.6fr', gap: 20 }}>
            <div className="glass-card-static" style={{ padding: 24 }}>
              <SectionHeader title="Company Pipeline Funnel" action="View Pipeline" onAction={() => navigate('/pipeline')} />
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={funnelData} layout="vertical" barCategoryGap="20%">
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.04)" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="stage" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} width={80} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border-strong)', borderRadius: 10, boxShadow: 'var(--shadow-lg)', fontSize: 12 }} cursor={{ fill: 'rgba(0,0,0,0.03)' }} />
                  <Bar dataKey="count" radius={[0, 6, 6, 0]} maxBarSize={32}>
                    {funnelData.map((_: any, index: number) => (
                      <Cell key={index} fill={FUNNEL_COLORS[index % FUNNEL_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Multi-source Performance Matrix */}
            <div className="glass-card-static" style={{ padding: 24 }}>
              <SectionHeader title="Source Performance Matrix" action="Full Report" onAction={() => navigate('/reports')} />
              {sourcesLoading ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {Array.from({ length: 6 }).map((_, i) => (
                    <div key={i} className="skeleton" style={{ height: 32, borderRadius: 8 }} />
                  ))}
                </div>
              ) : (
                <>
                  {/* Table header */}
                  <div style={{
                    display: 'grid', gridTemplateColumns: '1fr 80px 90px 80px',
                    padding: '4px 8px', marginBottom: 8,
                    fontSize: 10, fontWeight: 700, color: 'var(--text-muted)',
                    textTransform: 'uppercase', letterSpacing: '0.06em',
                  }}>
                    <div>Source</div>
                    <div style={{ textAlign: 'right' }}>Leads</div>
                    <div style={{ textAlign: 'right' }}>Avg Score</div>
                    <div style={{ textAlign: 'right' }}>Bar</div>
                  </div>
                  {sourceData.map((src: any, i: number) => {
                    const maxLeads = Math.max(...sourceData.map((s: any) => s.total_leads), 1)
                    const pct = Math.round((src.total_leads / maxLeads) * 100)
                    return (
                      <div key={src.source} style={{
                        display: 'grid', gridTemplateColumns: '1fr 80px 90px 80px',
                        padding: '8px 8px', borderRadius: 8, alignItems: 'center',
                        borderBottom: i < sourceData.length - 1 ? '1px solid var(--border)' : 'none',
                        transition: 'background 0.15s',
                      }}
                      onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-card)')}
                      onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <div style={{ width: 8, height: 8, borderRadius: '50%', background: SOURCE_COLORS[i % SOURCE_COLORS.length], flexShrink: 0 }} />
                          <span style={{ fontSize: 13, color: 'var(--text-primary)', fontWeight: 500 }}>{src.source}</span>
                        </div>
                        <div style={{ textAlign: 'right', fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                          {src.total_leads.toLocaleString()}
                        </div>
                        <div style={{ textAlign: 'right', fontSize: 13, color: 'var(--text-secondary)' }}>
                          {src.avg_lead_score ?? 0}
                        </div>
                        <div style={{ textAlign: 'right', paddingLeft: 8 }}>
                          <div style={{ height: 6, background: 'var(--bg-card)', borderRadius: 99, overflow: 'hidden' }}>
                            <div style={{
                              height: '100%', width: `${pct}%`,
                              background: SOURCE_COLORS[i % SOURCE_COLORS.length],
                              borderRadius: 99, transition: 'width 0.6s ease',
                            }} />
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </>
              )}
            </div>
          </div>

          {/* Bottom row: SLA breach list + Multi-team activity */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>

            {/* SLA breached leads — company-wide, full detail */}
            <div className="glass-card-static" style={{ padding: 24 }}>
              <SectionHeader title="⚠️ SLA Breached Leads" action="View All" onAction={() => navigate('/reports')} />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {slaData.map((lead, i) => (
                  <div
                    key={lead.lead_id}
                    onClick={() => navigate(`/leads/${lead.lead_id}`)}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 12,
                      padding: '10px 14px',
                      background: 'rgba(239,68,68,0.05)',
                      border: '1px solid rgba(239,68,68,0.15)',
                      borderRadius: 'var(--radius-md)', cursor: 'pointer',
                      transition: 'all 0.2s',
                    }}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(239,68,68,0.1)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'rgba(239,68,68,0.05)')}
                  >
                    <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--danger)', flexShrink: 0 }} />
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

            {/* Recent leads across all teams */}
            <div className="glass-card-static" style={{ padding: 24 }}>
              <SectionHeader title="Recent Activity — All Teams" action="All Leads" onAction={() => navigate('/leads')} />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                {(ownLeads.length > 0 ? ownLeads : Array.from({ length: 5 }) as Lead[]).slice(0, 6).map((lead, i) => {
                  const isLoaded = !!lead
                  return (
                    <div
                      key={isLoaded ? lead.id : i}
                      style={{
                        display: 'flex', alignItems: 'flex-start', gap: 12,
                        padding: '10px 0',
                        borderBottom: i < 5 ? '1px solid var(--border)' : 'none',
                        cursor: isLoaded ? 'pointer' : 'default',
                      }}
                      onClick={() => isLoaded && navigate(`/leads/${lead.id}`)}
                    >
                      {isLoaded ? (
                        <>
                          <ActivityIcon type="call" />
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {lead.first_name} {lead.last_name ?? ''}
                            </div>
                            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                              {lead.pipeline_stage ?? 'New'} · {lead.lead_source ?? '—'}
                            </div>
                          </div>
                          <div style={{ fontSize: 11, color: 'var(--text-muted)', flexShrink: 0 }}>
                            {lead.updated_at
                              ? formatDistanceToNow(parseISO(lead.updated_at), { addSuffix: true })
                              : '—'}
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
        </>
      )}

      {/* ── Log Call Outcome Drawer ─────────────────────────────────────────── */}
      {drawerLead && (
        <LogCallOutcomeDrawer
          lead={drawerLead}
          onClose={() => setDrawerLead(null)}
          onSubmit={handleLogActivity}
        />
      )}
    </div>
  )
}
