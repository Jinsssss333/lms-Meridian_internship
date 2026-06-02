import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  Cell
} from 'recharts';
import { reportsApi } from '../api/reports';
import { Clock, TrendingDown, AlertTriangle, Zap, Download } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import type { SourcePerformance, SLABreachReport, AgingReport, StageMetrics } from '../types';

type ReportTab = 'source' | 'sla' | 'aging' | 'funnel';

const TAB_CONFIG: { key: ReportTab; label: string; icon: React.ReactNode }[] = [
  { key: 'source', label: 'Source Performance', icon: <Zap size={14} /> },
  { key: 'funnel', label: 'Pipeline Funnel', icon: <TrendingDown size={14} /> },
  { key: 'sla', label: 'SLA Breach Report', icon: <AlertTriangle size={14} /> },
  { key: 'aging', label: 'Aging Report', icon: <Clock size={14} /> },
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
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title">Reports & Analytics</h1>
          <p className="page-subtitle">SLA breach and aging views are separate — they answer different questions</p>
        </div>
        <button className="btn btn-ghost"><Download size={15} /> Export</button>
      </div>

      {/* Tab Navigation */}
      <div className="report-tabs">
        {TAB_CONFIG.map(tab => (
          <button
            key={tab.key}
            className={`report-tab ${activeTab === tab.key ? 'report-tab--active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>

      {/* ── SOURCE PERFORMANCE MATRIX ─────────────────────────────────────── */}
      {activeTab === 'source' && (
        <div className="report-content">
          <div className="report-section-title">
            Origin Channel · Total Volume · Contacted % · Conversion Rate % · Avg Entry Score
          </div>

          {/* Bar Chart */}
          <div className="chart-card">
            <div className="chart-card__title">Lead Volume by Source</div>
            {sourceLoading ? <div className="chart-skeleton" /> : (
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={sourceData ?? []} barSize={28}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                  <XAxis dataKey="source" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{ background: '#1e1e2e', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }}
                    labelStyle={{ color: '#e2e8f0' }}
                  />
                  <Bar dataKey="total_leads" name="Total Leads" fill="#6366f1" radius={[4,4,0,0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Source Performance Table */}
          <div className="data-card">
            <table className="report-table">
              <thead>
                <tr>
                  <th>Origin Channel</th>
                  <th>Total Leads</th>
                  <th>Contacted %</th>
                  <th>Conversion Rate %</th>
                  <th>Avg Entry Score</th>
                </tr>
              </thead>
              <tbody>
                {(sourceData ?? []).map(row => (
                  <tr key={row.source}>
                    <td>
                      <div className="source-name">
                        <div className="source-dot" />
                        {row.source || 'Unknown'}
                      </div>
                    </td>
                    <td>{row.total_leads.toLocaleString()}</td>
                    <td>
                      <div className="pct-bar">
                        <div className="pct-fill pct-fill--blue" style={{ width: `${row.contacted_pct}%` }} />
                        <span>{row.contacted_pct.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td>
                      <div className="pct-bar">
                        <div className={`pct-fill ${row.converted_pct > 20 ? 'pct-fill--green' : 'pct-fill--amber'}`}
                          style={{ width: `${row.converted_pct}%` }} />
                        <span>{row.converted_pct.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td>
                      <span className={`score-badge score-badge--${
                        row.avg_lead_score >= 70 ? 'hot' : row.avg_lead_score >= 40 ? 'warm' : 'cold'
                      }`}>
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
        <div className="report-content">
          {funnelLoading ? <div className="chart-skeleton" /> : (
            <>
              {/* Funnel Visual */}
              <div className="funnel-container">
                {(funnelData?.stages ?? []).map((stage, i) => {
                  const maxCount = Math.max(...(funnelData?.stages ?? []).map(s => s.lead_count), 1);
                  const width = Math.max(20, (stage.lead_count / maxCount) * 100);
                  return (
                    <div key={stage.stage} className="funnel-stage">
                      <div className="funnel-label">
                        <span>{stage.stage}</span>
                        <span className="funnel-count">{stage.lead_count.toLocaleString()}</span>
                      </div>
                      <div className="funnel-bar-wrap">
                        <div
                          className="funnel-bar"
                          style={{
                            width: `${width}%`,
                            background: STAGE_COLORS[stage.stage] ?? '#6366f1',
                          }}
                        />
                      </div>
                      <div className="funnel-meta">
                        <span>Avg {stage.avg_time_in_stage_hours.toFixed(0)}h in stage</span>
                        {stage.sla_breach_count > 0 && (
                          <span className="text-danger">⚠ {stage.sla_breach_count} SLA breaches</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Drop-off Chart */}
              <div className="chart-card">
                <div className="chart-card__title">Avg Time in Stage (Hours)</div>
                <ResponsiveContainer width="100%" height={250}>
                  <BarChart data={funnelData?.stages ?? []} barSize={28}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                    <XAxis dataKey="stage" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ background: '#1e1e2e', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }}
                    />
                    <Bar dataKey="avg_time_in_stage_hours" name="Avg Hours" radius={[4,4,0,0]}>
                      {(funnelData?.stages ?? []).map((entry) => (
                        <Cell key={entry.stage} fill={STAGE_COLORS[entry.stage] ?? '#6366f1'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </>
          )}
        </div>
      )}

      {/* ── SLA BREACH REPORT ─────────────────────────────────────────────── */}
      {activeTab === 'sla' && (
        <div className="report-content">
          <div className="report-section-note">
            ⚡ SLA breach = lead exceeded its allowed time in the current stage.
            Separate from aging (which tracks time since last contact).
          </div>
          <div className="data-card">
            {slaLoading ? <div className="skeleton-rows" /> : (
              <table className="report-table">
                <thead>
                  <tr>
                    <th>Lead</th>
                    <th>Stage</th>
                    <th>Agent</th>
                    <th>Breached At</th>
                    <th>Hours Overdue</th>
                  </tr>
                </thead>
                <tbody>
                  {(slaData ?? []).length === 0 ? (
                    <tr><td colSpan={5} className="table-empty">✅ No SLA breaches</td></tr>
                  ) : (
                    (slaData ?? []).map(row => (
                      <tr key={row.lead_id} className="row-danger-subtle">
                        <td>
                          <div className="lead-mini">
                            <div className="lead-avatar lead-avatar--sm">
                              {row.lead_name[0]}
                            </div>
                            {row.lead_name}
                          </div>
                        </td>
                        <td><span className="stage-chip">{row.stage}</span></td>
                        <td>{row.agent_name ?? '—'}</td>
                        <td className="text-muted">
                          {row.breached_at
                            ? formatDistanceToNow(new Date(row.breached_at), { addSuffix: true })
                            : '—'}
                        </td>
                        <td>
                          <span className={`overdue-badge ${row.hours_overdue > 48 ? 'overdue-badge--critical' : 'overdue-badge--warning'}`}>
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
        <div className="report-content">
          <div className="report-section-note">
            🕰 Aging = time since last meaningful contact (call outcome, not just a record open).
            Separate from SLA breach.
          </div>
          <div className="data-card">
            {agingLoading ? <div className="skeleton-rows" /> : (
              <table className="report-table">
                <thead>
                  <tr>
                    <th>Lead</th>
                    <th>Stage</th>
                    <th>Agent</th>
                    <th>Days Since Contact</th>
                  </tr>
                </thead>
                <tbody>
                  {(agingData ?? []).length === 0 ? (
                    <tr><td colSpan={4} className="table-empty">✅ All leads recently contacted</td></tr>
                  ) : (
                    (agingData ?? []).map(row => (
                      <tr key={row.lead_id} className={row.days_since_contact > 7 ? 'row-danger-subtle' : ''}>
                        <td>
                          <div className="lead-mini">
                            <div className="lead-avatar lead-avatar--sm">
                              {row.lead_name[0]}
                            </div>
                            {row.lead_name}
                          </div>
                        </td>
                        <td><span className="stage-chip">{row.stage}</span></td>
                        <td>{row.agent_name ?? '—'}</td>
                        <td>
                          <span className={`age-indicator ${
                            row.days_since_contact > 14 ? 'age-indicator--critical' :
                            row.days_since_contact > 7 ? 'age-indicator--warning' : ''
                          }`}>
                            {row.days_since_contact.toFixed(1)} days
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
