import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import { Plus, Users, TrendingUp, Settings } from 'lucide-react';
import toast from 'react-hot-toast';
import type { Team } from '../types';

export default function TeamsPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({ name: '', description: '' });

  const { data, isLoading } = useQuery<{ items: Team[]; total: number }>({
    queryKey: ['teams'],
    queryFn: () => apiClient.get('/teams').then(r => r.data),
  });

  const createMutation = useMutation({
    mutationFn: (p: typeof form) => apiClient.post('/teams', p),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['teams'] }); setShowModal(false); toast.success('Team created'); },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Failed to create team'),
  });

  if (isLoading) return <div className="page-loading"><div className="spinner" /></div>;

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title">Teams</h1>
          <p className="page-subtitle">{data?.total ?? 0} teams · Performance-Weighted routing active</p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={15} /> New Team
        </button>
      </div>

      <div className="team-grid">
        {(data?.items ?? []).map(team => (
          <div key={team.id} className={`team-card ${!team.is_active ? 'team-card--inactive' : ''}`}>
            <div className="team-card__header">
              <div className="team-icon"><Users size={20} /></div>
              <div>
                <div className="team-name">{team.name}</div>
                {team.description && <div className="team-desc">{team.description}</div>}
              </div>
            </div>
            <div className="team-stats">
              <div className="team-stat">
                <span className="team-stat__value">{team.team_size ?? team.member_count ?? 0}</span>
                <span className="team-stat__label">Members</span>
              </div>
              <div className="team-stat">
                <span className="team-stat__value team-stat__value--green">
                  {(team.team_conversion_rate || 0).toFixed(1)}%
                </span>
                <span className="team-stat__label">Conversion Rate</span>
              </div>
              <div className="team-stat">
                <span className="team-stat__value">
                  P<sub>team</sub> = {(team.team_conversion_rate || 0) > 0 ? ((team.team_conversion_rate || 0) / 20).toFixed(2) : '—'}
                </span>
                <span className="team-stat__label">Performance Multiplier</span>
              </div>
            </div>
            <div className="team-card__footer">
              <span className={`status-dot ${team.is_active ? 'status-dot--active' : 'status-dot--inactive'}`}>
                {team.is_active ? 'Active' : 'Inactive'}
              </span>
              {team.tl_id && <span className="team-tl">TL assigned</span>}
            </div>
          </div>
        ))}
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">Create Team</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Team Name</label>
                <input className="form-input" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} />
              </div>
              <div className="form-group">
                <label>Description</label>
                <input className="form-input" value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} />
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-ghost" onClick={() => setShowModal(false)}>Cancel</button>
              <button className="btn btn-primary" disabled={createMutation.isPending} onClick={() => createMutation.mutate(form)}>
                Create Team
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
