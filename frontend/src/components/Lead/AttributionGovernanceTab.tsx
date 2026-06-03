import { Target, Shield, History, MapPin } from 'lucide-react';
import type { Lead } from '../../types';
import { format } from 'date-fns';

interface AttributionGovernanceTabProps {
  lead: Lead;
}

export default function AttributionGovernanceTab({ lead }: AttributionGovernanceTabProps) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 20 }}>
      {/* ── Attribution Lineage ── */}
      <div className="glass-card-static" style={{ padding: 20, gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 20, display: 'flex', alignItems: 'center', gap: 6 }}>
          <Target size={16} /> Multi-Touch Attribution Lineage
        </h3>
        
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16, padding: '12px 16px', background: 'var(--bg-input)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: 32, height: 32, borderRadius: '50%', background: 'rgba(99,102,241,0.1)', color: 'var(--accent-primary)' }}>
              1
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>First Touch Source</div>
              <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>{lead.first_touch_source || lead.lead_source || 'Unknown Origin'}</div>
            </div>
            <div style={{ padding: '4px 8px', background: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 4, fontSize: 11, color: 'var(--text-muted)' }}>
              Locked
            </div>
          </div>

          <div style={{ width: 2, height: 16, background: 'var(--border)', margin: '0 31px' }} />

          <div style={{ display: 'flex', alignItems: 'center', gap: 16, padding: '12px 16px', background: 'var(--bg-input)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: 32, height: 32, borderRadius: '50%', background: 'rgba(16,185,129,0.1)', color: 'var(--success)' }}>
              <MapPin size={14} />
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Last Touch Source</div>
              <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>{lead.last_touch_source || 'Direct Traffic'}</div>
            </div>
            {lead.utm_campaign && (
              <div style={{ padding: '4px 8px', background: 'rgba(99,102,241,0.05)', border: '1px solid rgba(99,102,241,0.2)', color: 'var(--accent-primary)', borderRadius: 4, fontSize: 11, fontWeight: 600 }}>
                {lead.utm_campaign}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* ── Re-engagement Tracker ── */}
      <div className="glass-card-static" style={{ padding: 20 }}>
        <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
          <History size={16} /> Re-engagement Tracking
        </h3>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingBottom: 16, borderBottom: '1px solid var(--border)', marginBottom: 16 }}>
          <div>
            <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>Recycled Count</div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Times reactivated from Archive</div>
          </div>
          <div style={{ fontSize: 18, fontWeight: 800, color: 'var(--text-primary)' }}>0</div>
        </div>
        <div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Status History</div>
          <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', marginTop: 4 }}>
            Initially created on {format(new Date(lead.created_at), 'MMM d, yyyy')}
          </div>
        </div>
      </div>

      {/* ── Suppression Registry ── */}
      <div className="glass-card-static" style={{ padding: 20 }}>
        <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
          <Shield size={16} /> Bulk Campaign Suppression
        </h3>
        
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: 13, color: 'var(--text-primary)' }}>National DND Registry</span>
            <span style={{ fontSize: 12, fontWeight: 600, color: lead.dnd_registered ? 'var(--danger)' : 'var(--success)' }}>
              {lead.dnd_registered ? 'Blocked (DND)' : 'Clear'}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: 13, color: 'var(--text-primary)' }}>Manual Opt-Out (STOP)</span>
            <span style={{ fontSize: 12, fontWeight: 600, color: lead.opted_out ? 'var(--danger)' : 'var(--success)' }}>
              {lead.opted_out ? 'Suppressed' : 'Clear'}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: 13, color: 'var(--text-primary)' }}>Active Negotiating Exclusion</span>
            <span style={{ fontSize: 12, fontWeight: 600, color: lead.pipeline_stage === 'Negotiating' ? 'var(--warning)' : 'var(--success)' }}>
              {lead.pipeline_stage === 'Negotiating' ? 'Excluded from Bulk' : 'Clear'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
