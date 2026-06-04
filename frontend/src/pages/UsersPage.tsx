import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import { Plus, UserCheck, UserX, Edit2, Shield, ToggleLeft, ToggleRight } from 'lucide-react';
import { Badge } from '../components/UI/Badge';
import DataTable from '../components/UI/DataTable';
import toast from 'react-hot-toast';
import type { User, UserRole } from '../types';
import type { PaginatedResponse } from '../types';

const ROLES: UserRole[] = ['Sales Head', 'TL', 'Sales Executive', 'Admin'];

const getErrorMsg = (e: any, fallback: string) => {
  const detail = e?.response?.data?.detail;
  return typeof detail === 'string' 
    ? detail 
    : (Array.isArray(detail) ? detail[0]?.msg : fallback) ?? fallback;
};

export default function UsersPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editUser, setEditUser] = useState<User | null>(null);
  const [form, setForm] = useState({ first_name: '', last_name: '', email: '', password: '', role: 'Sales Executive' as UserRole, max_active_leads_cap: 50 });

  const { data, isLoading } = useQuery<PaginatedResponse<User>>({
    queryKey: ['users'],
    queryFn: () => apiClient.get('/users?page_size=100').then(r => r.data),
  });

  const createMutation = useMutation({
    mutationFn: (payload: typeof form) => apiClient.post('/users', payload),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); setShowModal(false); toast.success('User created'); },
    onError: (e: any) => toast.error(getErrorMsg(e, 'Failed to create user')),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...payload }: { id: string } & Partial<typeof form>) =>
      apiClient.put(`/users/${id}`, payload),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); setEditUser(null); toast.success('User updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deactivateMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/users/${id}/deactivate`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); toast.success('User deactivated'); },
    onError: (e: any) => toast.error(getErrorMsg(e, 'Cannot deactivate — reassign leads first')),
  });

  const toggleRoutingMutation = useMutation({
    mutationFn: ({ id, eligible }: { id: string; eligible: boolean }) =>
      apiClient.put(`/users/${id}`, { is_eligible_for_routing: eligible }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });

  const columns = [
    {
      key: 'name',
      header: 'Agent',
      render: (u: User) => (
        <div className="lead-cell">
          <div className="lead-avatar">{u.first_name[0]}{u.last_name[0]}</div>
          <div>
            <div className="lead-name">{u.first_name} {u.last_name}</div>
            <div className="lead-sub">{u.email}</div>
          </div>
        </div>
      ),
    },
    {
      key: 'role',
      header: 'Role',
      render: (u: User) => <Badge type="role" value={u.role} />,
    },
    {
      key: 'team',
      header: 'Team',
      render: (u: User) => u.team_id ?? '—',
    },
    {
      key: 'leads',
      header: 'Active Leads',
      render: (u: User) => (
        u.role === 'Admin' ? <span style={{ color: 'var(--text-muted)' }}>—</span> :
        <div className="capacity-bar">
          <div className="capacity-fill"
            style={{ width: `${Math.min(100, (u.current_active_leads / u.max_active_leads_cap) * 100)}%` }} />
          <span>{u.current_active_leads}/{u.max_active_leads_cap}</span>
        </div>
      ),
    },
    {
      key: 'routing',
      header: 'Routing',
      render: (u: User) => (
        u.role === 'Admin' ? <span style={{ color: 'var(--text-muted)' }}>—</span> :
        <button
          className={`toggle-btn ${u.is_eligible_for_routing ? 'toggle-btn--on' : 'toggle-btn--off'}`}
          onClick={(e) => { e.stopPropagation(); toggleRoutingMutation.mutate({ id: u.id, eligible: !u.is_eligible_for_routing }); }}
          title={u.is_eligible_for_routing ? 'Click to disable routing' : 'Click to enable routing'}
        >
          {u.is_eligible_for_routing ? <ToggleRight size={18} /> : <ToggleLeft size={18} />}
          {u.is_eligible_for_routing ? 'Eligible' : 'Excluded'}
        </button>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (u: User) => (
        <span className={`status-dot ${u.is_active ? 'status-dot--active' : 'status-dot--inactive'}`}>
          {u.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: '',
      render: (u: User) => (
        <div className="row-actions" onClick={e => e.stopPropagation()}>
          <button className="btn btn-ghost btn-sm" title="Edit"
            onClick={() => { setEditUser(u); setShowModal(true); setForm({ first_name: u.first_name, last_name: u.last_name, email: u.email, password: '', role: u.role, max_active_leads_cap: u.max_active_leads_cap }); }}>
            <Edit2 size={14} />
          </button>
          {u.is_active && (
            <button className="btn btn-ghost btn-sm text-danger" title="Deactivate"
              onClick={() => { if (confirm(`Deactivate ${u.first_name}? Leads must be reassigned first.`)) deactivateMutation.mutate(u.id); }}>
              <UserX size={14} />
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title">Agents & Users</h1>
          <p className="page-subtitle">{data?.total ?? 0} total agents</p>
        </div>
        <button className="btn btn-primary" onClick={() => { setEditUser(null); setForm({ first_name: '', last_name: '', email: '', password: '', role: 'Sales Executive', max_active_leads_cap: 50 }); setShowModal(true); }}>
          <Plus size={15} /> Add Agent
        </button>
      </div>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(u: User) => u.id}
        emptyText="No users found"
      />

      {/* Create / Edit Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">{editUser ? 'Edit Agent' : 'Add New Agent'}</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-row">
                <div className="form-group">
                  <label>First Name</label>
                  <input className="form-input" value={form.first_name} onChange={e => setForm(f => ({ ...f, first_name: e.target.value }))} />
                </div>
                <div className="form-group">
                  <label>Last Name</label>
                  <input className="form-input" value={form.last_name} onChange={e => setForm(f => ({ ...f, last_name: e.target.value }))} />
                </div>
              </div>
              <div className="form-group">
                <label>Email</label>
                <input className="form-input" type="email" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} />
              </div>
              {!editUser && (
                <div className="form-group">
                  <label>Password</label>
                  <input className="form-input" type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
                </div>
              )}
              <div className="form-row">
                <div className="form-group">
                  <label>Role</label>
                  <select className="form-input" value={form.role} onChange={e => setForm(f => ({ ...f, role: e.target.value as UserRole }))}>
                    {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Max Active Leads Cap</label>
                  <input 
                    className="form-input" 
                    type="number" 
                    min={1} 
                    max={500} 
                    value={form.max_active_leads_cap || ''} 
                    onChange={e => {
                      const val = parseInt(e.target.value, 10);
                      setForm(f => ({ ...f, max_active_leads_cap: isNaN(val) ? 1 : Math.max(1, Math.min(500, val)) }));
                    }} 
                  />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-ghost" onClick={() => setShowModal(false)}>Cancel</button>
              <button className="btn btn-primary"
                disabled={createMutation.isPending || updateMutation.isPending}
                onClick={() => {
                  if (editUser) updateMutation.mutate({ id: editUser.id, ...form });
                  else createMutation.mutate(form);
                }}>
                {editUser ? 'Save Changes' : 'Create Agent'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
