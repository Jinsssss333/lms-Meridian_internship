import { useState } from 'react';
import { Clock, ShieldAlert, Activity, ArrowDownCircle } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import type { Lead } from '../../types';
import ScoreOverrideModal from './ScoreOverrideModal';
import StageRollbackModal from './StageRollbackModal';
import toast from 'react-hot-toast';

interface AdvancedOperationsTabProps {
  lead: Lead;
  isSLABreached: boolean;
  onOverrideScore: (newScore: number, justification: string) => Promise<void>;
  onStageRollback: (newStage: string, justification: string) => Promise<void>;
}

export default function AdvancedOperationsTab({ lead, isSLABreached, onOverrideScore, onStageRollback }: AdvancedOperationsTabProps) {
  const [showScoreModal, setShowScoreModal] = useState(false);
  const [showRollbackModal, setShowRollbackModal] = useState(false);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 20 }}>
      {/* ── Automation Clocks ── */}
      <div className="glass-card-static" style={{ padding: 20 }}>
        <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
          <Clock size={16} /> Automation Clocks
        </h3>
        
        {/* Age Clock */}
        <div style={{ marginBottom: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 6 }}>
            <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Age Clock</span>
            <span style={{ color: 'var(--text-muted)' }}>
              {lead.age_clock ? formatDistanceToNow(new Date(lead.age_clock)) : 'No contact'}
            </span>
          </div>
          <div style={{ height: 6, background: 'var(--bg-input)', borderRadius: 4, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: lead.age_clock ? '60%' : '0%', background: 'var(--accent-primary)', transition: 'width 1s' }} />
          </div>
        </div>

        {/* SLA Clock */}
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 6 }}>
            <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>SLA Stage Clock</span>
            <span style={{ color: isSLABreached ? 'var(--danger)' : 'var(--success)', fontWeight: 600 }}>
              {isSLABreached ? 'Breached' : 'Within SLA'}
            </span>
          </div>
          <div style={{ height: 6, background: 'var(--bg-input)', borderRadius: 4, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: isSLABreached ? '100%' : '40%', background: isSLABreached ? 'var(--danger)' : 'var(--success)', transition: 'width 1s' }} />
          </div>
        </div>
      </div>

      {/* ── Score Management ── */}
      <div className="glass-card-static" style={{ padding: 20 }}>
        <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
          <ShieldAlert size={16} /> Score Management
        </h3>
        
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Current Score</div>
            <div style={{ fontSize: 32, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>{lead.lead_score}</div>
          </div>
          
          <button 
            className="btn btn-sm"
            onClick={() => setShowScoreModal(true)}
            style={{ border: '1px solid var(--border)', background: 'var(--bg-surface)' }}
          >
            Override Score
          </button>
        </div>

        <div style={{ marginTop: 20, paddingTop: 16, borderTop: '1px solid var(--border)', fontSize: 12, color: 'var(--text-muted)' }}>
          Score calculated automatically based on demographic & behavioural signals. Manual overrides require administrative justification.
        </div>
      </div>

      {/* ── Controlled Pipeline Rollback ── */}
      <div className="glass-card-static" style={{ padding: 20, gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
          <ArrowDownCircle size={16} /> Controlled Stage Rollback
        </h3>
        
        <div style={{ display: 'flex', gap: 16, alignItems: 'flex-start' }}>
          <div style={{ flex: 1, fontSize: 13, color: 'var(--text-muted)', lineHeight: 1.5 }}>
            Authorized users can forcefully roll a lead backward in the pipeline. This action is closely monitored and requires a detailed operational justification.
          </div>
          <button 
            className="btn btn-sm"
            style={{ background: 'var(--bg-input)', color: 'var(--danger)', border: '1px solid var(--danger-muted)' }}
            onClick={() => setShowRollbackModal(true)}
          >
            Initiate Rollback
          </button>
        </div>
      </div>

      {showScoreModal && (
        <ScoreOverrideModal 
          lead={lead} 
          onClose={() => setShowScoreModal(false)}
          onSubmit={onOverrideScore} 
        />
      )}

      {showRollbackModal && (
        <StageRollbackModal
          lead={lead}
          onClose={() => setShowRollbackModal(false)}
          onSubmit={onStageRollback}
        />
      )}
    </div>
  );
}
