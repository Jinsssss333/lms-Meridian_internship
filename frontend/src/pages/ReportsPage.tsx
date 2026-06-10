import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell
} from 'recharts';
import { reportsApi } from '../api/reports';
import { Clock, TrendingDown, AlertTriangle, Zap, Download, Activity } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import type { SourcePerformance, SLABreachReport, AgingReport, StageMetrics } from '../types';

type ReportTab = 'source' | 'funnel' | 'sla' | 'aging';

const TAB_CONFIG: { key: ReportTab; label: string; icon: React.ReactNode }[] = [
  { key: 'source', label: 'Source Matrix', icon: <Zap size={16} /> },
  { key: 'funnel', label: 'Pipeline Funnel', icon: <TrendingDown size={16} /> },
  { key: 'sla', label: 'SLA Breaches', icon: <AlertTriangle size={16} /> },
  { key: 'aging', label: 'Aging Report', icon: <Clock size={16} /> },
];

const STAGE_COLORS: Record<string, string> = {
  'New': '#6366f1',
  'Contacted': '#8b5cf6',
  'Interested': '#a78bfa',
  'Negotiating': '#f59e0b',
  'Closed Won': '#10b981',
  'Closed Lost': '#ef4444',
};

export default function ReportsPage() {
  const [activeTab, setActiveTab] = useState<ReportTab>('source');

  const { data: sourceData, isLoading: sourceLoading } = useQuery<SourcePerformance[]>({
    queryKey: ['reports', 'source-performance'],
    queryFn: reportsApi.getSourcePerformance,
    staleTime: 60_000,
  });

  const { data: funnelData, isLoading: funnelLoading } = useQuery<{ stages: StageMetrics[] }>({
    queryKey: ['reports', 'pipeline-funnel'],
    queryFn: reportsApi.getPipelineFunnel,
    staleTime: 60_000,
  });

  const { data: slaData, isLoading: slaLoading } = useQuery<SLABreachReport[]>({
    queryKey: ['reports', 'sla-breach'],
    queryFn: () => reportsApi.getSLABreachReport(),
    staleTime: 30_000,
  });

  const { data: agingData, isLoading: agingLoading } = useQuery<AgingReport[]>({
    queryKey: ['reports', 'aging'],
    queryFn: () => reportsApi.getAgingReport(),
    staleTime: 60_000,
  });

  return (
    <div className="page-wrapper animate-fade-in" style={{ padding: '32px 40px' }}>
      <div style={{ marginBottom: 32, display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between' }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.02em', color: 'var(--text-primary)', marginBottom: 6 }}>
            Reports & Analytics
          </h1>
          <p style={{ fontSize: 14, color: 'var(--text-secondary)' }}>
            Deep insights into lead sources, pipeline velocity, SLA compliance, and agent performance.
          </p>
        </div>
        <button className="btn btn-primary" style={{ background: 'var(--grad-primary)', padding: '0 16px', height: 40, fontSize: 13, fontWeight: 600 }}>
          <Download size={16} /> Export Data
        </button>
      </div>

      {/* Modern Tabs */}
      <div style={{
        display: 'flex', gap: 12, marginBottom: 32,
        borderBottom: '1px solid var(--border)', paddingBottom: 16, overflowX: 'auto'
      }}>
        {TAB_CONFIG.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            style={{
              display: 'flex', alignItems: 'center', gap: 8,
              padding: '10px 20px', borderRadius: 'var(--radius-full)',
              fontSize: 14, fontWeight: 600, cursor: 'pointer',
              background: activeTab === tab.key ? 'var(--bg-card-hover)' : 'transparent',
              color: activeTab === tab.key ? 'var(--accent-primary)' : 'var(--text-secondary)',
              border: `1px solid ${activeTab === tab.key ? 'var(--border-strong)' : 'transparent'}`,
              transition: 'all 0.2s',
              whiteSpace: 'nowrap'
            }}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── SOURCE PERFORMANCE MATRIX ─────────────────────────────────────── */}
      {activeTab === 'source' && (
        <div className="animate-slide-up">
          <div className="glass-card" style={{ padding: 24, marginBottom: 24 }}>
            <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 20 }}>Lead Volume by Source</h3>
            {sourceLoading ? <div className="skeleton" style={{ height: 280, borderRadius: 'var(--radius-md)' }} /> : (
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={sourceData ?? []} barSize={32}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.05)" vertical={false} />
                  <XAxis dataKey="source" axisLine={false} tickLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 12 }} dy={10} />
                  <YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 12 }} dx={-10} />
                  <Tooltip
                    cursor={{ fill: 'rgba(0,0,0,0.02)' }}
                    contentStyle={{ background: 'rgba(15,15,26,0.95)', border: '1px solid var(--border-strong)', borderRadius: 12, boxShadow: 'var(--shadow-lg)' }}
                    labelStyle={{ color: 'var(--text-primary)', fontWeight: 600, marginBottom: 4 }}
                  />
                  <Bar dataKey="total_leads" name="Total Leads" radius={[6, 6, 0, 0]}>
                    {(sourceData ?? []).map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={`url(#color-${index % 3})`} />
                    ))}
                  </Bar>
                  <defs>
                    <linearGradient id="color-0" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#6366f1" /><stop offset="100%" stopColor="#4f46e5" /></linearGradient>
                    <linearGradient id="color-1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#06b6d4" /><stop offset="100%" stopColor="#0891b2" /></linearGradient>
                    <linearGradient id="color-2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8b5cf6" /><stop offset="100%" stopColor="#7c3aed" /></linearGradient>
                  </defs>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="glass-card" style={{ overflow: 'hidden' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
              <thead>
                <tr style={{ background: 'var(--bg-card)', borderBottom: '1px solid var(--border)' }}>
                  <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700, letterSpacing: '0.05em' }}>Origin Channel</th>
                  <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700, letterSpacing: '0.05em' }}>Total Leads</th>
                  <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700, letterSpacing: '0.05em' }}>Contacted %</th>
                  <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700, letterSpacing: '0.05em' }}>Conversion Rate %</th>
                  <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700, letterSpacing: '0.05em' }}>Avg Entry Score</th>
                </tr>
              </thead>
              <tbody>
                {(sourceData ?? []).map((row, i) => (
                  <tr key={row.source} style={{ borderBottom: i === (sourceData?.length ?? 0) - 1 ? 'none' : '1px solid var(--border)', background: 'transparent', transition: 'background 0.2s' }}>
                    <td style={{ padding: '16px 24px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontWeight: 600, color: 'var(--text-primary)' }}>
                        <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--accent-primary)', boxShadow: '0 0 10px var(--accent-primary)' }} />
                        {row.source || 'Unknown'}
                      </div>
                    </td>
                    <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{row.total_leads.toLocaleString()}</td>
                    <td style={{ padding: '16px 24px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div style={{ flex: 1, height: 6, background: 'var(--bg-input)', borderRadius: 99, overflow: 'hidden' }}>
                          <div style={{ width: `${row.contacted_pct}%`, height: '100%', background: '#06b6d4' }} />
                        </div>
                        <span style={{ fontSize: 13, color: 'var(--text-primary)', width: 40, textAlign: 'right' }}>{row.contacted_pct.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td style={{ padding: '16px 24px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div style={{ flex: 1, height: 6, background: 'var(--bg-input)', borderRadius: 99, overflow: 'hidden' }}>
                          <div style={{ width: `${row.converted_pct}%`, height: '100%', background: row.converted_pct > 20 ? '#10b981' : '#f59e0b' }} />
                        </div>
                        <span style={{ fontSize: 13, color: 'var(--text-primary)', width: 40, textAlign: 'right' }}>{row.converted_pct.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td style={{ padding: '16px 24px' }}>
                      <span style={{
                        display: 'inline-block', padding: '4px 12px', borderRadius: 99, fontSize: 13, fontWeight: 700,
                        background: row.avg_lead_score >= 70 ? 'rgba(239,68,68,0.15)' : row.avg_lead_score >= 40 ? 'rgba(245,158,11,0.15)' : 'rgba(99,102,241,0.15)',
                        color: row.avg_lead_score >= 70 ? 'var(--danger)' : row.avg_lead_score >= 40 ? '#f59e0b' : 'var(--info)'
                      }}>
                        {row.avg_lead_score.toFixed(0)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ── PIPELINE FUNNEL ───────────────────────────────────────────────── */}
      {activeTab === 'funnel' && (
        <div className="animate-slide-up">
          {funnelLoading ? <div className="skeleton" style={{ height: 400, borderRadius: 'var(--radius-lg)' }} /> : (
            <div className="glass-card" style={{ padding: 32 }}>
              <div style={{ display: 'flex', gap: 40, alignItems: 'center' }}>
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <h3 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 20 }}>Conversion Funnel</h3>
                  {(funnelData?.stages ?? []).map((stage, i) => {
                    const maxCount = Math.max(...(funnelData?.stages ?? []).map(s => s.lead_count), 1);
                    const width = Math.max(20, (stage.lead_count / maxCount) * 100);
                    return (
                      <div key={stage.stage} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}>
                          <span style={{ color: 'var(--text-secondary)', fontWeight: 600 }}>{stage.stage}</span>
                          <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>{stage.lead_count.toLocaleString()}</span>
                        </div>
                        <div style={{ position: 'relative', width: '100%', height: 28, background: 'var(--bg-input)', borderRadius: 14, overflow: 'hidden' }}>
                          <div style={{
                            position: 'absolute', top: 0, left: 0, height: '100%', width: `${width}%`,
                            background: STAGE_COLORS[stage.stage] ?? '#6366f1',
                            borderRadius: 14, transition: 'width 1s cubic-bezier(0.4, 0, 0.2, 1)'
                          }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
                
                <div style={{ flex: 1 }}>
                  <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 20 }}>Avg Time in Stage (Hours)</h3>
                  <ResponsiveContainer width="100%" height={300}>
                    <BarChart data={funnelData?.stages ?? []} barSize={28}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.05)" vertical={false} />
                      <XAxis dataKey="stage" axisLine={false} tickLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} dy={10} />
                      <YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} dx={-10} />
                      <Tooltip
                        cursor={{ fill: 'rgba(0,0,0,0.02)' }}
                        contentStyle={{ background: 'rgba(15,15,26,0.95)', border: '1px solid var(--border-strong)', borderRadius: 12, boxShadow: 'var(--shadow-lg)' }}
                      />
                      <Bar dataKey="avg_time_in_stage_hours" name="Avg Hours" radius={[6, 6, 0, 0]}>
                        {(funnelData?.stages ?? []).map((entry) => (
                          <Cell key={entry.stage} fill={STAGE_COLORS[entry.stage] ?? '#6366f1'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── SLA BREACH REPORT ─────────────────────────────────────────────── */}
      {activeTab === 'sla' && (
        <div className="animate-slide-up">
          <div style={{
            background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)',
            padding: '16px 20px', borderRadius: 'var(--radius-lg)', marginBottom: 24,
            display: 'flex', gap: 12, alignItems: 'center', color: '#fca5a5', fontSize: 14
          }}>
            <AlertTriangle size={20} />
            <p>SLA breaches indicate leads that have exceeded their allowed maximum time in a particular stage.</p>
          </div>

          <div className="glass-card" style={{ overflow: 'hidden' }}>
            {slaLoading ? <div className="skeleton" style={{ height: 200 }} /> : (
              <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
                <thead>
                  <tr style={{ background: 'var(--bg-card)', borderBottom: '1px solid var(--border)' }}>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Lead</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Stage</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Agent</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Breached At</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {(slaData ?? []).length === 0 ? (
                    <tr><td colSpan={5} style={{ padding: 40, textAlign: 'center', color: 'var(--success)' }}>✅ Zero SLA breaches across the organization.</td></tr>
                  ) : (
                    (slaData ?? []).map((row, i) => (
                      <tr key={row.lead_id} style={{ borderBottom: i === (slaData?.length ?? 0) - 1 ? 'none' : '1px solid var(--border)', background: 'rgba(239,68,68,0.03)' }}>
                        <td style={{ padding: '16px 24px', display: 'flex', alignItems: 'center', gap: 12 }}>
                          <div style={{ width: 32, height: 32, borderRadius: '50%', background: 'var(--grad-primary)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, color: 'var(--text-primary)', fontSize: 12 }}>
                            {row.lead_name[0]}
                          </div>
                          <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{row.lead_name}</span>
                        </td>
                        <td style={{ padding: '16px 24px' }}>
                          <span style={{ background: 'var(--bg-input)', padding: '4px 10px', borderRadius: 6, fontSize: 12, color: 'var(--text-secondary)' }}>
                            {row.stage}
                          </span>
                        </td>
                        <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{row.agent_name ?? '—'}</td>
                        <td style={{ padding: '16px 24px', color: 'var(--text-muted)' }}>
                          {row.breached_at ? formatDistanceToNow(new Date(row.breached_at), { addSuffix: true }) : '—'}
                        </td>
                        <td style={{ padding: '16px 24px' }}>
                          <span style={{
                            display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 12px', borderRadius: 99, fontSize: 12, fontWeight: 700,
                            background: row.hours_overdue > 48 ? 'rgba(239,68,68,0.15)' : 'rgba(245,158,11,0.15)',
                            color: row.hours_overdue > 48 ? 'var(--danger)' : '#f59e0b',
                            border: `1px solid ${row.hours_overdue > 48 ? 'rgba(239,68,68,0.3)' : 'rgba(245,158,11,0.3)'}`
                          }}>
                            {row.hours_overdue > 48 ? <AlertTriangle size={12} /> : <Clock size={12} />}
                            {row.hours_overdue.toFixed(1)}h overdue
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {/* ── AGING REPORT ──────────────────────────────────────────────────── */}
      {activeTab === 'aging' && (
        <div className="animate-slide-up">
          <div style={{
            background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.2)',
            padding: '16px 20px', borderRadius: 'var(--radius-lg)', marginBottom: 24,
            display: 'flex', gap: 12, alignItems: 'center', color: '#fcd34d', fontSize: 14
          }}>
            <Clock size={20} />
            <p>Aging tracks time since the last meaningful contact with a lead, highlighting stale relationships.</p>
          </div>

          <div className="glass-card" style={{ overflow: 'hidden' }}>
            {agingLoading ? <div className="skeleton" style={{ height: 200 }} /> : (
              <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
                <thead>
                  <tr style={{ background: 'var(--bg-card)', borderBottom: '1px solid var(--border)' }}>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Lead</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Stage</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Agent</th>
                    <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Idle Time</th>
                  </tr>
                </thead>
                <tbody>
                  {(agingData ?? []).length === 0 ? (
                    <tr><td colSpan={4} style={{ padding: 40, textAlign: 'center', color: 'var(--success)' }}>✅ All leads have been contacted recently.</td></tr>
                  ) : (
                    (agingData ?? []).map((row, i) => (
                      <tr key={row.lead_id} style={{ borderBottom: i === (agingData?.length ?? 0) - 1 ? 'none' : '1px solid var(--border)' }}>
                        <td style={{ padding: '16px 24px', display: 'flex', alignItems: 'center', gap: 12 }}>
                          <div style={{ width: 32, height: 32, borderRadius: '50%', background: 'var(--bg-input)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, color: 'var(--text-secondary)', fontSize: 12 }}>
                            {row.lead_name[0]}
                          </div>
                          <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{row.lead_name}</span>
                        </td>
                        <td style={{ padding: '16px 24px' }}>
                          <span style={{ background: 'var(--bg-input)', padding: '4px 10px', borderRadius: 6, fontSize: 12, color: 'var(--text-secondary)' }}>
                            {row.stage}
                          </span>
                        </td>
                        <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{row.agent_name ?? '—'}</td>
                        <td style={{ padding: '16px 24px' }}>
                          <span style={{
                            display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 12px', borderRadius: 99, fontSize: 12, fontWeight: 700,
                            background: row.days_since_contact > 14 ? 'rgba(239,68,68,0.15)' : row.days_since_contact > 7 ? 'rgba(245,158,11,0.15)' : 'rgba(99,102,241,0.15)',
                            color: row.days_since_contact > 14 ? 'var(--danger)' : row.days_since_contact > 7 ? '#f59e0b' : 'var(--info)'
                          }}>
                            {row.days_since_contact > 14 ? <AlertTriangle size={12} /> : <Activity size={12} />}
                            {row.days_since_contact.toFixed(1)} days idle
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
