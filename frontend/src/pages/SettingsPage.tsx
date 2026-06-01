import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import { Webhook, Clock, Shield, Sliders } from 'lucide-react';
import toast from 'react-hot-toast';
import type { SLAPolicy } from '../types';

export default function SettingsPage() {
  const qc = useQueryClient();

  const { data: slaPolicies } = useQuery<SLAPolicy[]>({
    queryKey: ['sla-policies'],
    queryFn: () => apiClient.get('/reports/sla-policies').then(r => r.data).catch(() => []),
  });

  const { data: webhooks } = useQuery({
    queryKey: ['webhooks'],
    queryFn: () => apiClient.get('/webhooks').then(r => r.data).catch(() => ({ items: [] })),
  });

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">SLA policies · Webhook endpoints · System configuration</p>
        </div>
      </div>

      {/* SLA Policies */}
      <div className="settings-section">
        <div className="settings-section__header">
          <Clock size={16} />
          <h2>SLA Policies</h2>
        </div>
        <div className="data-card">
          <table className="report-table">
            <thead>
              <tr>
                <th>Stage</th>
                <th>Lead Type</th>
                <th>Max Hours</th>
                <th>Agent Escalation</th>
                <th>TL Escalation</th>
                <th>Head Escalation</th>
                <th>Active</th>
              </tr>
            </thead>
            <tbody>
              {(slaPolicies ?? []).length === 0 ? (
                <tr><td colSpan={7} className="table-empty">No SLA policies configured</td></tr>
              ) : (
                (slaPolicies ?? []).map(p => (
                  <tr key={p.id}>
                    <td><strong>{p.stage}</strong></td>
                    <td>{p.lead_type ?? 'All'}</td>
                    <td>{p.max_hours}h</td>
                    <td>{p.escalation_agent_hours ? `${p.escalation_agent_hours}h` : '—'}</td>
                    <td>{p.escalation_tl_hours ? `${p.escalation_tl_hours}h` : '—'}</td>
                    <td>{p.escalation_head_hours ? `${p.escalation_head_hours}h` : '—'}</td>
                    <td>
                      <span className={`status-dot ${p.is_active ? 'status-dot--active' : 'status-dot--inactive'}`}>
                        {p.is_active ? 'Active' : 'Off'}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Webhooks */}
      <div className="settings-section">
        <div className="settings-section__header">
          <Webhook size={16} />
          <h2>Webhook Endpoints</h2>
        </div>
        <div className="data-card">
          <table className="report-table">
            <thead>
              <tr><th>Name</th><th>URL</th><th>Events</th><th>Active</th></tr>
            </thead>
            <tbody>
              {((webhooks as any)?.items ?? []).length === 0 ? (
                <tr><td colSpan={4} className="table-empty">No webhooks registered</td></tr>
              ) : (
                ((webhooks as any)?.items ?? []).map((w: any) => (
                  <tr key={w.id}>
                    <td>{w.name}</td>
                    <td><code className="url-code">{w.url}</code></td>
                    <td><div className="events-list">{(w.events ?? []).map((e: string) => <span key={e} className="event-tag">{e}</span>)}</div></td>
                    <td><span className={`status-dot ${w.is_active ? 'status-dot--active' : 'status-dot--inactive'}`}>{w.is_active ? 'Active' : 'Off'}</span></td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* System Info */}
      <div className="settings-section">
        <div className="settings-section__header">
          <Sliders size={16} />
          <h2>System Configuration</h2>
        </div>
        <div className="config-grid">
          <div className="config-item">
            <span className="config-label">Fuzzy Match Threshold</span>
            <span className="config-value">≥ 90% Levenshtein</span>
          </div>
          <div className="config-item">
            <span className="config-label">Paid Lead SLA</span>
            <span className="config-value">5 minutes (flag red at 1h)</span>
          </div>
          <div className="config-item">
            <span className="config-label">Grace Period Limit</span>
            <span className="config-value">1 per lead per quarter</span>
          </div>
          <div className="config-item">
            <span className="config-label">HOT Lead Threshold</span>
            <span className="config-value">Score ≥ 85</span>
          </div>
          <div className="config-item">
            <span className="config-label">Assignment Formula</span>
            <span className="config-value">Weight × P<sub>team</sub> (Performance-Weighted RR)</span>
          </div>
          <div className="config-item">
            <span className="config-label">Daily Digest</span>
            <span className="config-value">7:00 AM IST (Celery Beat)</span>
          </div>
        </div>
      </div>
    </div>
  );
}
