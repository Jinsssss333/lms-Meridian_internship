import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Phone, Mail, User, Clock, Shield, ArrowLeft, Lock,
  AlertTriangle, CheckCircle, Activity, MessageSquare,
  UserPlus, ChevronRight, Star
} from 'lucide-react';
import {
  useLead, useLeadActivity, useChangeStage, useLogActivity,
  useScoreOverride, useRollbackStage
} from '../hooks/useLeads';
import { Badge } from '../components/UI/Badge';
import { formatDistanceToNow, format } from 'date-fns';
import toast from 'react-hot-toast';
import type { LeadActivityLog } from '../types';
import AdvancedOperationsTab from '../components/Lead/AdvancedOperationsTab';
import AttributionGovernanceTab from '../components/Lead/AttributionGovernanceTab';

const STAGES = ['New', 'Contacted', 'Interested', 'Negotiating', 'Closed Won', 'Closed Lost'];

const ACTIVITY_ICONS: Record<string, React.ReactNode> = {
  call_logged: <Phone size={13} />,
  email_sent: <Mail size={13} />,
  stage_changed: <ChevronRight size={13} />,
  assigned: <UserPlus size={13} />,
  sla_breached: <AlertTriangle size={13} />,
  note_added: <MessageSquare size={13} />,
  opt_out: <Shield size={13} />,
};

export default function LeadDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { data: lead, isLoading } = useLead(id!);
  const { data: activityData } = useLeadActivity(id!);
  const changeStage = useChangeStage();
  const logActivity = useLogActivity();
  const overrideScore = useScoreOverride();
  const rollbackStage = useRollbackStage();

  const [newNote, setNewNote] = useState('');
  const [logType, setLogType] = useState('call_logged');
  const [isMeaningful, setIsMeaningful] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'operations' | 'governance'>('overview');

  if (isLoading) return <div className="page-loading"><div className="spinner" /></div>;
  if (!lead) return <div className="page-empty">Lead not found</div>;

  const isOverdue = lead.paid_lead_flagged;
  const isSLABreached = lead.sla_breached;
  
  // Derived state from activity data
  const isManualOverride = activityData?.some(
    a => a.activity_type === 'SCORED' && a.activity_metadata?.override_by_role
  );
  
  const hasRepeatedRollback = activityData?.some(
    a => a.activity_type === 'NOTE_ADDED' && a.activity_metadata?.flag_type === 'repeated_rollback'
  );

  async function handleStageChange(stage: string) {
    try {
      await changeStage.mutateAsync({ leadId: lead!.id, stage });
      toast.success(`Stage updated to ${stage}`);
    } catch {
      toast.error('Failed to update stage');
    }
  }

  async function handleLogActivity() {
    if (!newNote.trim()) return;
    try {
      await logActivity.mutateAsync({
        leadId: lead!.id,
        activityType: logType,
        description: newNote,
        isMeaningfulContact: isMeaningful,
      });
      setNewNote('');
      toast.success('Activity logged');
    } catch {
      toast.error('Failed to log activity');
    }
  }

  async function handleOverrideScore(newScore: number, justification: string) {
    try {
      await overrideScore.mutateAsync({
        leadId: lead!.id,
        newScore,
        reason: justification,
      });
      toast.success('Score overridden and logged securely');
    } catch {
      toast.error('Failed to override score');
    }
  }

  async function handleStageRollback(newStage: string, justification: string) {
    try {
      await rollbackStage.mutateAsync({
        leadId: lead!.id,
        stage: newStage,
        reason: justification,
      });
      toast.success(`Stage rolled back to ${newStage}`);
    } catch {
      toast.error('Failed to rollback stage');
    }
  }

  return (
    <div className="page-wrapper">
      {/* Back + Header */}
      <div className="detail-header">
        <button className="btn btn-ghost btn-sm" onClick={() => navigate('/leads')}>
          <ArrowLeft size={15} /> Back
        </button>
        <div className="detail-title-row">
          <div className="lead-avatar lead-avatar--lg">
            {lead.first_name[0]}{lead.last_name?.[0] ?? ''}
          </div>
          <div>
            <div className="detail-name">
              {lead.first_name} {lead.last_name ?? ''}
              {isOverdue && <span className="flag-red ml-2"><AlertTriangle size={14} /> OVERDUE</span>}
            </div>
            <div className="detail-meta">
              <Badge type="status" value={lead.status} />
              <Badge type="tier" value={lead.lead_score_tier ?? 'cold'} />
              <Badge type="stage" value={lead.pipeline_stage ?? 'New'} />
              {isManualOverride && (
                <span style={{ fontSize: 11, fontWeight: 700, padding: '2px 6px', borderRadius: 4, background: 'var(--danger-muted)', color: 'var(--danger)' }}>
                  Manual Override
                </span>
              )}
              <span className="detail-id">#{lead.id.slice(0, 8)}</span>
            </div>
          </div>
        </div>
      </div>

      {/* SLA & Rollback Alert Banners */}
      {hasRepeatedRollback && (
        <div className="alert-banner alert-banner--danger" style={{ marginBottom: 16 }}>
          <AlertTriangle size={16} />
          Sales Head Review Required: Lead has been forcefully rolled back multiple times.
        </div>
      )}
      {(isOverdue || isSLABreached) && (
        <div className={`alert-banner ${isOverdue ? 'alert-banner--danger' : 'alert-banner--warning'}`}>
          <AlertTriangle size={16} />
          {isOverdue
            ? 'Paid lead overdue — auto-flagged. Assign immediately.'
            : 'SLA deadline breached for this stage.'}
        </div>
      )}

      {/* Tabs Navigation */}
      <div style={{ display: 'flex', gap: 24, borderBottom: '1px solid var(--border)', marginBottom: 24 }}>
        {[
          { id: 'overview', label: 'Overview' },
          { id: 'operations', label: 'Operations & Scoring' },
          { id: 'governance', label: 'Attribution & Governance' }
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            style={{
              padding: '12px 4px',
              fontSize: 14,
              fontWeight: 600,
              color: activeTab === tab.id ? 'var(--accent-primary)' : 'var(--text-secondary)',
              borderBottom: `2px solid ${activeTab === tab.id ? 'var(--accent-primary)' : 'transparent'}`,
              background: 'transparent',
              borderTop: 'none', borderLeft: 'none', borderRight: 'none',
              cursor: 'pointer',
              marginBottom: -1,
              transition: 'all 0.2s',
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === 'operations' && (
        <AdvancedOperationsTab 
          lead={lead} 
          isSLABreached={isSLABreached} 
          onOverrideScore={handleOverrideScore}
          onStageRollback={handleStageRollback}
        />
      )}

      {activeTab === 'governance' && (
        <AttributionGovernanceTab lead={lead} />
      )}

      {activeTab === 'overview' && (
        <div className="detail-grid">
        {/* LEFT: Info cards */}
        <div className="detail-left">
          {/* Contact Info */}
          <div className="info-card">
            <div className="info-card__title"><User size={14} /> Contact Information</div>
            <div className="info-row">
              <span className="info-label">Email</span>
              <span className="info-value">{lead.email ?? '—'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Phone</span>
              <span className="info-value mono-text">{lead.phone ?? '—'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Preference</span>
              <span className="info-value">{lead.contact_preference ?? '—'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Window</span>
              <span className="info-value">{lead.preferred_contact_window ?? '—'}</span>
            </div>
          </div>

          {/* Lead Details */}
          <div className="info-card">
            <div className="info-card__title"><Star size={14} /> Lead Details</div>
            <div className="info-row">
              <span className="info-label">Source</span>
              <span className="info-value">{lead.lead_source ?? '—'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Type</span>
              <span className="info-value">{lead.lead_type === 'paid' ? '💰 Paid' : '🌱 Self-Sourced'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Deal Size</span>
              <span className="info-value">
                {lead.deal_size ? `₹${lead.deal_size.toLocaleString('en-IN')}` : '—'}
              </span>
            </div>
            <div className="info-row">
              <span className="info-label">Score</span>
              <div className="score-display">
                <div className="score-progress">
                  <div className={`score-fill score-fill--${lead.lead_score_tier ?? 'cold'}`}
                    style={{ width: `${lead.lead_score}%` }} />
                </div>
                <span>{lead.lead_score}/100</span>
              </div>
            </div>
            <div className="info-row">
              <span className="info-label">UTM Source</span>
              <span className="info-value">{lead.utm_source ?? '—'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Campaign</span>
              <span className="info-value">{lead.utm_campaign ?? '—'}</span>
            </div>
          </div>

          {/* Ownership */}
          <div className="info-card">
            <div className="info-card__title"><UserPlus size={14} /> Assignment</div>
            <div className="info-row">
              <span className="info-label">Owner</span>
              <span className="info-value">{lead.primary_owner_id ?? 'Unassigned'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">Collaborator</span>
              <span className="info-value">{lead.secondary_collaborator_id ?? '—'}</span>
            </div>
            <div className="info-row">
              <span className="info-label">TL</span>
              <span className="info-value">{lead.assigned_tl_id ?? '—'}</span>
            </div>
          </div>

          {/* SLA Status */}
          <div className="info-card">
            <div className="info-card__title"><Clock size={14} /> SLA & Timing</div>
            <div className="info-row">
              <span className="info-label">Age Clock</span>
              <span className="info-value">
                {lead.age_clock
                  ? formatDistanceToNow(new Date(lead.age_clock), { addSuffix: true })
                  : 'No contact yet'}
              </span>
            </div>
            <div className="info-row">
              <span className="info-label">SLA Status</span>
              <span className={`info-value ${lead.sla_breached ? 'text-danger' : 'text-success'}`}>
                {lead.sla_breached ? '❌ Breached' : '✅ OK'}
              </span>
            </div>
            <div className="info-row">
              <span className="info-label">Grace Used</span>
              <span className="info-value">{lead.grace_extension_count}/1 this quarter</span>
            </div>
            <div className="info-row">
              <span className="info-label">Opted Out</span>
              <span className={`info-value ${lead.opted_out ? 'text-danger' : ''}`}>
                {lead.opted_out ? '⛔ Yes' : 'No'}
              </span>
            </div>
          </div>

          {/* Stage Changer */}
          <div className="info-card">
            <div className="info-card__title"><Activity size={14} /> Change Stage</div>
            <div className="stage-pipeline">
              {STAGES.map((stage, i) => (
                <button
                  key={stage}
                  className={`stage-btn ${lead.pipeline_stage === stage ? 'stage-btn--active' : ''} ${
                    stage.includes('Closed') ? (stage === 'Closed Won' ? 'stage-btn--won' : 'stage-btn--lost') : ''
                  }`}
                  onClick={() => handleStageChange(stage)}
                >
                  <span className="stage-num">{i + 1}</span>
                  {stage}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* RIGHT: Activity Timeline */}
        <div className="detail-right">
          {/* Log Activity Form */}
          <div className="info-card">
            <div className="info-card__title"><MessageSquare size={14} /> Log Activity</div>
            <div className="activity-form">
              <select
                className="filter-select"
                value={logType}
                onChange={e => setLogType(e.target.value)}
              >
                <option value="call_logged">📞 Call Logged</option>
                <option value="email_sent">📧 Email Sent</option>
                <option value="sms_sent">💬 SMS Sent</option>
                <option value="whatsapp_sent">📱 WhatsApp Sent</option>
                <option value="note_added">📝 Note</option>
              </select>
              <textarea
                className="activity-textarea"
                placeholder="Describe the outcome…"
                value={newNote}
                onChange={e => setNewNote(e.target.value)}
                rows={3}
              />
              <label className="filter-toggle">
                <input
                  type="checkbox"
                  checked={isMeaningful}
                  onChange={e => setIsMeaningful(e.target.checked)}
                />
                <span>Meaningful contact (resets age clock)</span>
              </label>
              <button
                className="btn btn-primary"
                onClick={handleLogActivity}
                disabled={!newNote.trim() || logActivity.isPending}
              >
                {logActivity.isPending ? 'Logging…' : 'Log Activity'}
              </button>
            </div>
          </div>

          {/* Timeline */}
          <div className="info-card activity-timeline">
            <div className="info-card__title"><Activity size={14} /> Activity Timeline</div>
            {activityData && activityData.length > 0 ? (
              <div className="timeline">
                {(activityData as LeadActivityLog[]).map((log) => (
                  <div key={log.id} className={`timeline-item ${log.is_meaningful_contact ? 'timeline-item--meaningful' : ''}`}>
                    <div className="timeline-icon">
                      {ACTIVITY_ICONS[log.activity_type] ?? <Activity size={13} />}
                    </div>
                    <div className="timeline-content">
                      <div className="timeline-type">{log.activity_type.replace(/_/g, ' ')}</div>
                      {log.description && (
                        <div className="timeline-desc">{log.description}</div>
                      )}
                      <div className="timeline-time">
                        {format(new Date(log.created_at), 'MMM d, yyyy HH:mm')}
                        {log.is_meaningful_contact && (
                          <span className="meaningful-badge">⚡ Meaningful Contact</span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty-timeline">No activity logged yet</div>
            )}
          </div>
        </div>
      </div>
      )}
    </div>
  );
}
