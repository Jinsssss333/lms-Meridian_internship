import { useState } from 'react';
import { X, ShieldAlert } from 'lucide-react';
import type { Lead } from '../../types';

interface ScoreOverrideModalProps {
  lead: Lead;
  onClose: () => void;
  onSubmit: (newScore: number, justification: string) => Promise<void>;
}

export default function ScoreOverrideModal({ lead, onClose, onSubmit }: ScoreOverrideModalProps) {
  const [score, setScore] = useState<number | ''>(lead.lead_score);
  const [justification, setJustification] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (score === '' || !justification.trim()) return;

    setIsSubmitting(true);
    try {
      await onSubmit(Number(score), justification.trim());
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
              <ShieldAlert size={16} />
            </div>
            <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>Override Lead Score</h3>
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose} type="button">
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 20 }}>
            <div style={{ background: 'var(--bg-input)', padding: 12, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Current Score</div>
              <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)' }}>{lead.lead_score}</div>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 6 }}>
                New Score (0-100) <span style={{ color: 'var(--danger)' }}>*</span>
              </label>
              <input
                type="number"
                min="0" max="100"
                className="form-input"
                value={score}
                onChange={e => {
                  const val = parseInt(e.target.value, 10);
                  setScore(isNaN(val) ? '' : Math.max(0, Math.min(100, val)));
                }}
                required
                autoFocus
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 6 }}>
                Mandatory Justification <span style={{ color: 'var(--danger)' }}>*</span>
              </label>
              <textarea
                className="form-input"
                rows={3}
                placeholder="Explain why this score is being manually overridden..."
                value={justification}
                onChange={e => setJustification(e.target.value)}
                required
                style={{ resize: 'vertical' }}
              />
              <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>
                This justification will be permanently stored in the immutable audit log.
              </p>
            </div>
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
              disabled={score === '' || !justification.trim() || isSubmitting}
              style={{ background: 'var(--danger)', borderColor: 'var(--danger)' }}
            >
              {isSubmitting ? 'Saving Override...' : 'Confirm Override'}
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
