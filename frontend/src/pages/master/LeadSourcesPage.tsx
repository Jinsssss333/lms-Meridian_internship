import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit2, Trash2, Search, Globe } from 'lucide-react';
import toast from 'react-hot-toast';
import { masterApi } from '../../api/master';
import { useAuth } from '../../hooks/useAuth';
import type { LeadSource } from '../../types';

const BLANK_FORM = { name: '', default_followup_channel: '', daily_intake_cap: '', weekly_intake_cap: '', is_active: true };

export default function LeadSourcesPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canWrite = user?.role === 'Admin' || user?.role === 'Sales Head';

  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const limit = 20;

  const [showModal, setShowModal] = useState(false);
  const [editItem, setEditItem] = useState<LeadSource | null>(null);
  const [form, setForm] = useState(BLANK_FORM);

  const { data, isLoading } = useQuery<{ items: LeadSource[]; total: number }>({
    queryKey: ['lead-sources', search, page],
    queryFn: () => masterApi.getLeadSources({ search, skip: page * limit, limit }),
  });

  const createMutation = useMutation({
    mutationFn: (d: unknown) => masterApi.createLeadSource(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['lead-sources'] }); closeModal(); toast.success('Lead Source created'); },
    onError: () => toast.error('Failed to create'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...d }: { id: string } & Record<string, unknown>) => masterApi.updateLeadSource(id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['lead-sources'] }); closeModal(); toast.success('Updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => masterApi.deleteLeadSource(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['lead-sources'] }); toast.success('Deleted'); },
    onError: () => toast.error('Delete failed'),
  });

  function openAdd() { setEditItem(null); setForm(BLANK_FORM); setShowModal(true); }
  function openEdit(item: LeadSource) {
    setEditItem(item);
    setForm({ name: item.name, default_followup_channel: item.default_followup_channel ?? '', daily_intake_cap: item.daily_intake_cap?.toString() ?? '', weekly_intake_cap: item.weekly_intake_cap?.toString() ?? '', is_active: item.is_active });
    setShowModal(true);
  }
  function closeModal() { setShowModal(false); setEditItem(null); }

  function handleSubmit() {
    const payload = {
      name: form.name.trim(),
      default_followup_channel: form.default_followup_channel || undefined,
      daily_intake_cap: form.daily_intake_cap ? parseInt(form.daily_intake_cap) : undefined,
      weekly_intake_cap: form.weekly_intake_cap ? parseInt(form.weekly_intake_cap) : undefined,
      is_active: form.is_active,
    };
    if (!payload.name) { toast.error('Name is required'); return; }
    if (editItem) updateMutation.mutate({ id: editItem.id, ...payload });
    else createMutation.mutate(payload);
  }

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / limit);

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Globe size={20} style={{ color: 'var(--accent-blue)' }} /> Lead Source
          </h1>
          <p className="page-subtitle">{total} total sources</p>
        </div>
        {canWrite && (
          <button className="btn btn-primary" onClick={openAdd}>
            <Plus size={15} /> Add Source
          </button>
        )}
      </div>

      {/* Search */}
      <div style={{ marginBottom: 16, display: 'flex', gap: 10, alignItems: 'center' }}>
        <div style={{ position: 'relative', flex: 1, maxWidth: 320 }}>
          <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
          <input
            className="form-input"
            style={{ paddingLeft: 32 }}
            placeholder="Search lead sources..."
            value={search}
            onChange={e => { setSearch(e.target.value); setPage(0); }}
          />
        </div>
      </div>

      {/* Table */}
      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['SR No', 'Name', 'Default Channel', 'Daily Cap', 'Weekly Cap', 'Status', ...(canWrite ? ['Edit', 'Delete'] : [])].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={canWrite ? 8 : 6} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No lead sources found</td></tr>
              ) : items.map((item, idx) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{page * limit + idx + 1}</td>
                  <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.name}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.default_followup_channel || '—'}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.daily_intake_cap ?? '—'}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.weekly_intake_cap ?? '—'}</td>
                  <td style={{ padding: '10px 14px' }}>
                    <span className={`status-dot ${item.is_active ? 'status-dot--active' : 'status-dot--inactive'}`}>
                      {item.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  {canWrite && (
                    <>
                      <td style={{ padding: '10px 14px' }}>
                        <button className="btn btn-ghost btn-sm" onClick={() => openEdit(item)} title="Edit">
                          <Edit2 size={14} />
                        </button>
                      </td>
                      <td style={{ padding: '10px 14px' }}>
                        <button className="btn btn-ghost btn-sm" style={{ color: 'var(--danger)' }}
                          onClick={() => { if (confirm(`Delete "${item.name}"?`)) deleteMutation.mutate(item.id); }}
                          title="Delete">
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 14, fontSize: 13, color: 'var(--text-secondary)' }}>
          <span>Showing {page * limit + 1}–{Math.min((page + 1) * limit, total)} of {total}</span>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className="btn btn-ghost btn-sm" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
            <button className="btn btn-ghost btn-sm" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
          </div>
        </div>
      )}

      {/* Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={closeModal}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">{editItem ? 'Edit Lead Source' : 'Add Lead Source'}</h2>
              <button className="modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Name <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="e.g. Google Ads" />
              </div>
              <div className="form-group">
                <label>Default Followup Channel</label>
                <select className="form-input" value={form.default_followup_channel} onChange={e => setForm(f => ({ ...f, default_followup_channel: e.target.value }))}>
                  <option value="">— Select —</option>
                  <option value="call">Call</option>
                  <option value="whatsapp">WhatsApp</option>
                  <option value="email">Email</option>
                  <option value="sms">SMS</option>
                </select>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Daily Intake Cap</label>
                  <input className="form-input" type="number" min={0} value={form.daily_intake_cap} onChange={e => setForm(f => ({ ...f, daily_intake_cap: e.target.value }))} placeholder="Unlimited" />
                </div>
                <div className="form-group">
                  <label>Weekly Intake Cap</label>
                  <input className="form-input" type="number" min={0} value={form.weekly_intake_cap} onChange={e => setForm(f => ({ ...f, weekly_intake_cap: e.target.value }))} placeholder="Unlimited" />
                </div>
              </div>
              <div className="form-group">
                <label>Status</label>
                <select className="form-input" value={form.is_active ? 'active' : 'inactive'} onChange={e => setForm(f => ({ ...f, is_active: e.target.value === 'active' }))}>
                  <option value="active">Active</option>
                  <option value="inactive">Inactive</option>
                </select>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-ghost" onClick={closeModal}>Cancel</button>
              <button className="btn btn-primary" disabled={createMutation.isPending || updateMutation.isPending} onClick={handleSubmit}>
                {editItem ? 'Save Changes' : 'Create'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
