import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit2, Trash2, Bookmark } from 'lucide-react';
import toast from 'react-hot-toast';
import { tasksApi } from '../../api/tasks';
import type { TaskLabel } from '../../types';

const BLANK_FORM = { name: '', color: '#6366f1', is_active: true };

export default function LabelMasterPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editItem, setEditItem] = useState<TaskLabel | null>(null);
  const [form, setForm] = useState(BLANK_FORM);

  const { data: labels, isLoading } = useQuery<TaskLabel[]>({
    queryKey: ['task-labels'],
    queryFn: () => tasksApi.getLabels(),
  });

  const createMutation = useMutation({
    mutationFn: (d: unknown) => tasksApi.createLabel(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-labels'] }); closeModal(); toast.success('Label created'); },
    onError: () => toast.error('Failed to create'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...d }: { id: string } & Record<string, unknown>) => tasksApi.updateLabel(id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-labels'] }); closeModal(); toast.success('Updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.deleteLabel(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-labels'] }); toast.success('Deleted'); },
    onError: () => toast.error('Delete failed'),
  });

  function openAdd() { setEditItem(null); setForm(BLANK_FORM); setShowModal(true); }
  function openEdit(item: TaskLabel) { setEditItem(item); setForm({ name: item.name, color: item.color, is_active: item.is_active }); setShowModal(true); }
  function closeModal() { setShowModal(false); setEditItem(null); }

  function handleSubmit() {
    if (!form.name.trim()) { toast.error('Name required'); return; }
    const payload = { name: form.name.trim(), color: form.color, is_active: form.is_active };
    if (editItem) updateMutation.mutate({ id: editItem.id, ...payload });
    else createMutation.mutate(payload);
  }

  const items = labels ?? [];

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Bookmark size={20} style={{ color: 'var(--accent-purple)' }} /> Label Master
          </h1>
          <p className="page-subtitle">{items.length} labels</p>
        </div>
        <button className="btn btn-primary" onClick={openAdd}><Plus size={15} /> Add Label</button>
      </div>

      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['SR No', 'Label Name', 'Color', 'Status', 'Edit', 'Delete'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={6} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No labels found</td></tr>
              ) : items.map((item, idx) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{idx + 1}</td>
                  <td style={{ padding: '10px 14px' }}>
                    <span style={{ padding: '4px 12px', borderRadius: 20, fontSize: 12, fontWeight: 700, background: item.color + '22', color: item.color, border: `1px solid ${item.color}55` }}>
                      {item.name}
                    </span>
                  </td>
                  <td style={{ padding: '10px 14px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <div style={{ width: 20, height: 20, borderRadius: '50%', background: item.color, border: '2px solid var(--border)' }} />
                      <span style={{ fontSize: 12, color: 'var(--text-muted)', fontFamily: 'monospace' }}>{item.color}</span>
                    </div>
                  </td>
                  <td style={{ padding: '10px 14px' }}>
                    <span className={`status-dot ${item.is_active ? 'status-dot--active' : 'status-dot--inactive'}`}>
                      {item.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td style={{ padding: '10px 14px' }}>
                    <button className="btn btn-ghost btn-sm" onClick={() => openEdit(item)}><Edit2 size={14} /></button>
                  </td>
                  <td style={{ padding: '10px 14px' }}>
                    <button className="btn btn-ghost btn-sm" style={{ color: 'var(--danger)' }}
                      onClick={() => { if (confirm(`Delete "${item.name}"?`)) deleteMutation.mutate(item.id); }}>
                      <Trash2 size={14} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={closeModal}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">{editItem ? 'Edit Label' : 'Add Label'}</h2>
              <button className="modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Label Name <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="e.g. High Priority" />
              </div>
              <div className="form-group">
                <label>Color</label>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <input type="color" value={form.color} onChange={e => setForm(f => ({ ...f, color: e.target.value }))}
                    style={{ width: 48, height: 40, borderRadius: 8, border: '1px solid var(--border)', cursor: 'pointer', padding: 2 }} />
                  <span style={{ fontSize: 13, color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{form.color}</span>
                  <span style={{ padding: '4px 12px', borderRadius: 20, fontSize: 12, fontWeight: 700, background: form.color + '22', color: form.color, border: `1px solid ${form.color}55` }}>
                    {form.name || 'Preview'}
                  </span>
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
