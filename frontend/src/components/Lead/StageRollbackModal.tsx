import { useState } from 'react';
import { X, ArrowDownCircle } from 'lucide-react';
import type { Lead } from '../../types';

interface StageRollbackModalProps {
  lead: Lead;
  onClose: () => void;
  onSubmit: (newStage: string, justification: string) => Promise<void>;
}

const STAGE_ORDER = ['New', 'Contacted', 'Interested', 'Negotiating', 'Closed Won', 'Closed Lost'];

export default function StageRollbackModal({ lead, onClose, onSubmit }: StageRollbackModalProps) {
  const currentStage = lead.pipeline_stage ?? 'New';
  const currentIdx = STAGE_ORDER.indexOf(currentStage);
  
  // Valid rollback targets: any stage before the current one, up to Negotiating.
  // Not allowed if Closed Won / Closed Lost.
  let validStages: string[] = [];
  if (currentIdx > 0 && currentIdx < 4) {
    validStages = STAGE_ORDER.slice(0, currentIdx).reverse();
  }

  const [targetStage, setTargetStage] = useState(validStages[0] || '');
  const [justification, setJustification] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetStage || !justification.trim()) return;

    setIsSubmitting(true);
    try {
      await onSubmit(targetStage, justification.trim());
      onClose();
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <div
        style={{
          position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
          zIndex: 400, backdropFilter: 'blur(4px)',
        }}
        onClick={onClose}
      />
      <div style={{
        position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%, -50%)',
        background: 'var(--bg-surface)', border: '1px solid var(--border)',
        borderRadius: 'var(--radius-lg)', boxShadow: 'var(--shadow-xl)',
        width: '100%', maxWidth: 480, zIndex: 401, overflow: 'hidden'
      }}>
        <div style={{
          padding: '16px 20px', borderBottom: '1px solid var(--border)',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          background: 'var(--bg-card)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ padding: 6, background: 'rgba(239,68,68,0.1)', color: 'var(--danger)', borderRadius: 6 }}>
              <ArrowDownCircle size={16} />
            </div>
            <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>Controlled Stage Rollback</h3>
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose} type="button">
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 20 }}>
            <div style={{ background: 'var(--bg-input)', padding: 12, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Current Stage</div>
              <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)' }}>{currentStage}</div>
            </div>

            {validStages.length === 0 ? (
              <div style={{ padding: 12, background: 'rgba(239,68,68,0.1)', color: 'var(--danger)', borderRadius: 8, fontSize: 13 }}>
                Lead cannot be rolled back from the current stage ({currentStage}).
              </div>
            ) : (
              <>
                <div>
                  <label style={{ display: 'block', fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 6 }}>
                    Target Rollback Stage <span style={{ color: 'var(--danger)' }}>*</span>
                  </label>
                  <select
                    className="form-input"
                    value={targetStage}
                    onChange={e => setTargetStage(e.target.value)}
                    required
                  >
                    {validStages.map(stage => (
                      <option key={stage} value={stage}>{stage}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 6 }}>
                    Mandatory Justification <span style={{ color: 'var(--danger)' }}>*</span>
                  </label>
                  <textarea
                    className="form-input"
                    rows={3}
                    placeholder="Explain why this lead is being forcefully rolled back..."
                    value={justification}
                    onChange={e => setJustification(e.target.value)}
                    required
                    style={{ resize: 'vertical' }}
                  />
                  <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>
                    This will log a Stage Rollback activity. Repeated rollbacks will trigger a Sales Head audit.
                  </p>
                </div>
              </>
            )}
          </div>

          <div style={{
            padding: '16px 24px', borderTop: '1px solid var(--border)',
            display: 'flex', justifyContent: 'flex-end', gap: 12,
            background: 'var(--bg-card)'
          }}>
            <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
            <button 
              type="submit" 
              className="btn btn-primary"
              disabled={validStages.length === 0 || !targetStage || !justification.trim() || isSubmitting}
              style={{ background: 'var(--danger)', borderColor: 'var(--danger)' }}
            >
              {isSubmitting ? 'Rolling Back...' : 'Confirm Rollback'}
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
