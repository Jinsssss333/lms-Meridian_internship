import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit2, Trash2, Tag } from 'lucide-react';
import toast from 'react-hot-toast';
import { tasksApi } from '../../api/tasks';
import type { TaskCategory } from '../../types';

const BLANK_FORM = { name: '', is_active: true };

export default function TaskCategoryPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editItem, setEditItem] = useState<TaskCategory | null>(null);
  const [form, setForm] = useState(BLANK_FORM);

  const { data: categories, isLoading } = useQuery<TaskCategory[]>({
    queryKey: ['task-categories'],
    queryFn: () => tasksApi.getCategories(),
  });

  const createMutation = useMutation({
    mutationFn: (d: unknown) => tasksApi.createCategory(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-categories'] }); closeModal(); toast.success('Category created'); },
    onError: () => toast.error('Failed to create'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...d }: { id: string } & Record<string, unknown>) => tasksApi.updateCategory(id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-categories'] }); closeModal(); toast.success('Updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.deleteCategory(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-categories'] }); toast.success('Deleted'); },
    onError: () => toast.error('Delete failed'),
  });

  function openAdd() { setEditItem(null); setForm(BLANK_FORM); setShowModal(true); }
  function openEdit(item: TaskCategory) { setEditItem(item); setForm({ name: item.name, is_active: item.is_active }); setShowModal(true); }
  function closeModal() { setShowModal(false); setEditItem(null); }

  function handleSubmit() {
    if (!form.name.trim()) { toast.error('Name required'); return; }
    const payload = { name: form.name.trim(), is_active: form.is_active };
    if (editItem) updateMutation.mutate({ id: editItem.id, ...payload });
    else createMutation.mutate(payload);
  }

  const items = categories ?? [];

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Tag size={20} style={{ color: 'var(--accent-blue)' }} /> Task Category
          </h1>
          <p className="page-subtitle">{items.length} categories</p>
        </div>
        <button className="btn btn-primary" onClick={openAdd}><Plus size={15} /> Add Category</button>
      </div>

      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['SR No', 'Category Name', 'Status', 'Edit', 'Delete'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={5} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No categories found</td></tr>
              ) : items.map((item, idx) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{idx + 1}</td>
                  <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.name}</td>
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
              <h2 className="modal-title">{editItem ? 'Edit Category' : 'Add Category'}</h2>
              <button className="modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Category Name <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="e.g. Follow-up Call" />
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
