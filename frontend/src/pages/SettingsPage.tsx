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
    <div className="page-wrapper animate-fade-in" style={{ padding: '32px 40px' }}>
      <div style={{ marginBottom: 32, display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between' }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.02em', color: 'var(--text-primary)', marginBottom: 6 }}>
            Settings
          </h1>
          <p style={{ fontSize: 14, color: 'var(--text-secondary)' }}>SLA policies · Webhook endpoints · System configuration</p>
        </div>
      </div>

      {/* SLA Policies */}
      <div className="glass-card-static" style={{ padding: 32, marginBottom: 32 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
          <Clock size={20} color="var(--text-secondary)" />
          <h2 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)' }}>SLA Policies</h2>
        </div>
        <div style={{ overflow: 'hidden', border: '1px solid var(--border)', borderRadius: 'var(--radius-lg)' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead>
              <tr style={{ background: 'var(--bg-input)', borderBottom: '1px solid var(--border)' }}>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Stage</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Lead Type</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Max Hours</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Agent Escalation</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>TL Escalation</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Head Escalation</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Active</th>
              </tr>
            </thead>
            <tbody>
              {(slaPolicies ?? []).length === 0 ? (
                <tr><td colSpan={7} style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>No SLA policies configured</td></tr>
              ) : (
                (slaPolicies ?? []).map(p => (
                  <tr key={p.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '16px 24px', color: 'var(--text-primary)' }}><strong>{p.stage}</strong></td>
                    <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{p.lead_type ?? 'All'}</td>
                    <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{p.max_hours}h</td>
                    <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{p.escalation_agent_hours ? `${p.escalation_agent_hours}h` : '—'}</td>
                    <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{p.escalation_tl_hours ? `${p.escalation_tl_hours}h` : '—'}</td>
                    <td style={{ padding: '16px 24px', color: 'var(--text-secondary)' }}>{p.escalation_head_hours ? `${p.escalation_head_hours}h` : '—'}</td>
                    <td style={{ padding: '16px 24px' }}>
                      <span className={p.is_active ? 'badge badge-active' : 'badge badge-none'}>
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
      <div className="glass-card-static" style={{ padding: 32, marginBottom: 32 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
          <Webhook size={20} color="var(--text-secondary)" />
          <h2 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)' }}>Webhook Endpoints</h2>
        </div>
        <div style={{ overflow: 'hidden', border: '1px solid var(--border)', borderRadius: 'var(--radius-lg)' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead>
              <tr style={{ background: 'var(--bg-input)', borderBottom: '1px solid var(--border)' }}>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Name</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>URL</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Events</th>
                <th style={{ padding: '16px 24px', fontSize: 12, textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>Active</th>
              </tr>
            </thead>
            <tbody>
              {((webhooks as any)?.items ?? []).length === 0 ? (
                <tr><td colSpan={4} style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>No webhooks registered</td></tr>
              ) : (
                ((webhooks as any)?.items ?? []).map((w: any) => (
                  <tr key={w.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '16px 24px', color: 'var(--text-primary)', fontWeight: 600 }}>{w.name}</td>
                    <td style={{ padding: '16px 24px' }}>
                      <code style={{ background: 'var(--bg-input)', padding: '4px 8px', borderRadius: '4px', fontSize: 12, color: 'var(--text-secondary)' }}>{w.url}</code>
                    </td>
                    <td style={{ padding: '16px 24px' }}>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {(w.events ?? []).map((e: string) => (
                          <span key={e} className="badge badge-none">{e}</span>
                        ))}
                      </div>
                    </td>
                    <td style={{ padding: '16px 24px' }}>
                      <span className={w.is_active ? 'badge badge-active' : 'badge badge-none'}>{w.is_active ? 'Active' : 'Off'}</span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* System Info */}
      <div className="glass-card-static" style={{ padding: 32, marginBottom: 32 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
          <Sliders size={20} color="var(--text-secondary)" />
          <h2 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)' }}>System Configuration</h2>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
          {[
            { label: 'Fuzzy Match Threshold', value: '≥ 90% Levenshtein' },
            { label: 'Paid Lead SLA', value: '5 minutes (flag red at 1h)' },
            { label: 'Grace Period Limit', value: '1 per lead per quarter' },
            { label: 'HOT Lead Threshold', value: 'Score ≥ 85' },
            { label: 'Assignment Formula', value: 'Weight × P(team) (Performance-Weighted RR)' },
            { label: 'Daily Digest', value: '7:00 AM IST (Celery Beat)' },
          ].map((item, i) => (
            <div key={i} style={{ padding: 16, border: '1px solid var(--border)', borderRadius: 'var(--radius-lg)', background: 'var(--bg-input)' }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 4 }}>
                {item.label}
              </div>
              <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>
                {item.value}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
