import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit2, Trash2, CheckSquare } from 'lucide-react';
import toast from 'react-hot-toast';
import { tasksApi } from '../../api/tasks';
import { usersApi } from '../../api/users';
import { contactsApi } from '../../api/contacts';
import type { ContactTask, TaskCategory, TaskLabel, Contact, User } from '../../types';

const BLANK_FORM = {
  title: '',
  category_id: '',
  contact_id: '',
  start_date: new Date().toISOString().split('T')[0],
  due_date: '',
  without_due_date: false,
  assigned_to_id: '',
  label_id: '',
  description: '',
  status: 'Incomplete' as 'Incomplete' | 'Complete' | 'Overdue',
};

export default function TasksPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editTask, setEditTask] = useState<ContactTask | null>(null);
  const [form, setForm] = useState(BLANK_FORM);
  const [filterStatus, setFilterStatus] = useState('');
  const [filterCategory, setFilterCategory] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(0);
  const limit = 20;

  const params: Record<string, unknown> = { skip: page * limit, limit };
  if (filterStatus) params.status = filterStatus;
  if (filterCategory) params.category_id = filterCategory;
  if (dateFrom) params.date_from = dateFrom;
  if (dateTo) params.date_to = dateTo;

  const { data, isLoading } = useQuery<{ items: ContactTask[]; total: number }>({
    queryKey: ['tasks', filterStatus, filterCategory, dateFrom, dateTo, page],
    queryFn: () => tasksApi.getTasks(params),
  });

  const { data: categories } = useQuery<TaskCategory[]>({
    queryKey: ['task-categories'],
    queryFn: () => tasksApi.getCategories(),
  });

  const { data: labels } = useQuery<TaskLabel[]>({
    queryKey: ['task-labels'],
    queryFn: () => tasksApi.getLabels(),
  });

  const { data: agents } = useQuery<User[]>({
    queryKey: ['agents'],
    queryFn: () => usersApi.getAgents(),
  });

  const { data: contactsData } = useQuery<{ items: Contact[] }>({
    queryKey: ['contacts-all'],
    queryFn: () => contactsApi.getContacts({ limit: 1000 }), // Simple approach for dropdown
  });
  const contactsList = contactsData?.items ?? [];

  const createMutation = useMutation({
    mutationFn: (d: unknown) => tasksApi.createTask(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['tasks'] }); closeModal(); toast.success('Task created'); },
    onError: () => toast.error('Failed to create task'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...d }: { id: string } & Record<string, unknown>) => tasksApi.updateTask(id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['tasks'] }); closeModal(); toast.success('Task updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.deleteTask(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['tasks'] }); toast.success('Deleted'); },
    onError: () => toast.error('Delete failed'),
  });

  function openAdd() { setEditTask(null); setForm(BLANK_FORM); setShowModal(true); }
  function openEdit(t: ContactTask) {
    setEditTask(t);
    setForm({ title: t.title, category_id: t.category_id ?? '', contact_id: t.contact_id ?? '', start_date: t.start_date, due_date: t.due_date ?? '', without_due_date: t.without_due_date, assigned_to_id: t.assigned_to_id, label_id: t.label_id ?? '', description: t.description ?? '', status: t.status });
    setShowModal(true);
  }
  function closeModal() { setShowModal(false); setEditTask(null); }

  function handleSubmit() {
    if (!form.title.trim()) { toast.error('Title required'); return; }
    const payload = { ...form, title: form.title.trim(), due_date: form.without_due_date ? undefined : (form.due_date || undefined), category_id: form.category_id || undefined, label_id: form.label_id || undefined, contact_id: form.contact_id || undefined };
    if (editTask) updateMutation.mutate({ id: editTask.id, ...payload });
    else createMutation.mutate(payload);
  }

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / limit);

  const statusColor = (s: string) => s === 'Complete' ? 'var(--success)' : s === 'Overdue' ? 'var(--danger)' : 'var(--text-secondary)';
  const statusBg = (s: string) => s === 'Complete' ? 'rgba(16,185,129,0.1)' : s === 'Overdue' ? 'rgba(239,68,68,0.1)' : 'var(--bg-input)';

  const catMap = Object.fromEntries((categories ?? []).map(c => [c.id, c.name]));
  const labelMap = Object.fromEntries((labels ?? []).map(l => [l.id, l]));
  const agentMap = Object.fromEntries((agents ?? []).map(a => [a.id, `${a.first_name} ${a.last_name ?? ''}`.trim()]));
  const contactMap = Object.fromEntries(contactsList.map(c => [c.id, c.contact_person]));

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <CheckSquare size={20} style={{ color: 'var(--accent-blue)' }} /> Tasks List
          </h1>
          <p className="page-subtitle">{total} total tasks</p>
        </div>
        <button className="btn btn-primary" onClick={openAdd}><Plus size={15} /> Add Task</button>
      </div>

      {/* Filters */}
      <div style={{ display: 'flex', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
        <select className="form-input" style={{ width: 160 }} value={filterStatus} onChange={e => { setFilterStatus(e.target.value); setPage(0); }}>
          <option value="">All Statuses</option>
          <option>Incomplete</option>
          <option>Complete</option>
          <option>Overdue</option>
        </select>
        <select className="form-input" style={{ width: 180 }} value={filterCategory} onChange={e => { setFilterCategory(e.target.value); setPage(0); }}>
          <option value="">All Categories</option>
          {(categories ?? []).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <input className="form-input" style={{ width: 160 }} type="date" value={dateFrom} onChange={e => { setDateFrom(e.target.value); setPage(0); }} placeholder="From" />
        <input className="form-input" style={{ width: 160 }} type="date" value={dateTo} onChange={e => { setDateTo(e.target.value); setPage(0); }} placeholder="To" />
      </div>

      {/* Table */}
      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['SR', 'Title', 'Category', 'Contact', 'Start Date', 'Due Date', 'Assigned To', 'Label', 'Status', 'Edit', 'Delete'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', whiteSpace: 'nowrap' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={11} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No tasks found</td></tr>
              ) : items.map((task, idx) => {
                const isOverdue = task.status === 'Overdue';
                const label = task.label_id ? labelMap[task.label_id] : null;
                return (
                  <tr key={task.id}
                    style={{ borderBottom: '1px solid var(--border)', background: isOverdue ? 'rgba(239,68,68,0.04)' : 'transparent', transition: 'background 0.15s' }}
                    onMouseEnter={e => { if (!isOverdue) e.currentTarget.style.background = 'var(--bg-input)'; }}
                    onMouseLeave={e => { e.currentTarget.style.background = isOverdue ? 'rgba(239,68,68,0.04)' : 'transparent'; }}>
                    <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{page * limit + idx + 1}</td>
                    <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)', maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{task.title}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{catMap[task.category_id ?? ''] ?? '—'}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{task.contact_id ? (contactMap[task.contact_id] ?? task.contact_id) : '—'}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{task.start_date}</td>
                    <td style={{ padding: '10px 14px', color: task.without_due_date ? 'var(--text-muted)' : 'var(--text-secondary)' }}>{task.without_due_date ? 'No due date' : (task.due_date ?? '—')}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{task.assigned_to_id ? (agentMap[task.assigned_to_id] ?? task.assigned_to_id) : '—'}</td>
                    <td style={{ padding: '10px 14px' }}>
                      {label ? (
                        <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 700, background: label.color + '22', color: label.color, border: `1px solid ${label.color}44` }}>
                          {label.name}
                        </span>
                      ) : '—'}
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      <span style={{ padding: '3px 8px', borderRadius: 6, fontSize: 12, fontWeight: 600, background: statusBg(task.status), color: statusColor(task.status) }}>
                        {task.status}
                      </span>
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      <button className="btn btn-ghost btn-sm" onClick={() => openEdit(task)}><Edit2 size={14} /></button>
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      <button className="btn btn-ghost btn-sm" style={{ color: 'var(--danger)' }}
                        onClick={() => { if (confirm('Delete task?')) deleteMutation.mutate(task.id); }}>
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {totalPages > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 14, fontSize: 13, color: 'var(--text-secondary)' }}>
          <span>Showing {page * limit + 1}–{Math.min((page + 1) * limit, total)} of {total}</span>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className="btn btn-ghost btn-sm" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
            <button className="btn btn-ghost btn-sm" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
          </div>
        </div>
      )}

      {/* Add/Edit Task Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={closeModal}>
          <div className="modal" style={{ maxWidth: 560 }} onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">{editTask ? 'Edit Task' : 'Add Task'}</h2>
              <button className="modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Title <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} placeholder="Task title" />
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Category</label>
                  <select className="form-input" value={form.category_id} onChange={e => setForm(f => ({ ...f, category_id: e.target.value }))}>
                    <option value="">— None —</option>
                    {(categories ?? []).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Label</label>
                  <select className="form-input" value={form.label_id} onChange={e => setForm(f => ({ ...f, label_id: e.target.value }))}>
                    <option value="">— None —</option>
                    {(labels ?? []).map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                </div>
              </div>
              <div className="form-group">
                <label>Contact (optional)</label>
                <select className="form-input" value={form.contact_id} onChange={e => setForm(f => ({ ...f, contact_id: e.target.value }))}>
                  <option value="">— Select Contact —</option>
                  {contactsList.map(c => <option key={c.id} value={c.id}>{c.contact_person} {c.company_name ? `(${c.company_name})` : ''}</option>)}
                </select>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Start Date</label>
                  <input className="form-input" type="date" value={form.start_date} onChange={e => setForm(f => ({ ...f, start_date: e.target.value }))} />
                </div>
                <div className="form-group">
                  <label>Due Date</label>
                  <input className="form-input" type="date" value={form.due_date} disabled={form.without_due_date} onChange={e => setForm(f => ({ ...f, due_date: e.target.value }))} />
                </div>
              </div>
              <div className="form-group" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input type="checkbox" id="no-due" checked={form.without_due_date} onChange={e => setForm(f => ({ ...f, without_due_date: e.target.checked, due_date: e.target.checked ? '' : f.due_date }))} style={{ cursor: 'pointer' }} />
                <label htmlFor="no-due" style={{ margin: 0, cursor: 'pointer', fontWeight: 500, color: 'var(--text-secondary)' }}>No due date</label>
              </div>
              <div className="form-group">
                <label>Assigned To <span style={{ color: 'var(--danger)' }}>*</span></label>
                <select className="form-input" value={form.assigned_to_id} onChange={e => setForm(f => ({ ...f, assigned_to_id: e.target.value }))}>
                  <option value="">— Select Agent —</option>
                  {(agents ?? []).map(a => <option key={a.id} value={a.id}>{a.first_name} {a.last_name ?? ''}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Status</label>
                <select className="form-input" value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value as typeof form.status }))}>
                  <option>Incomplete</option>
                  <option>Complete</option>
                  <option>Overdue</option>
                </select>
              </div>
              <div className="form-group">
                <label>Description</label>
                <textarea className="form-input" rows={3} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} placeholder="Optional description..." style={{ resize: 'vertical' }} />
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-ghost" onClick={closeModal}>Cancel</button>
              <button className="btn btn-primary" disabled={createMutation.isPending || updateMutation.isPending} onClick={handleSubmit}>
                {editTask ? 'Save Changes' : 'Create Task'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
