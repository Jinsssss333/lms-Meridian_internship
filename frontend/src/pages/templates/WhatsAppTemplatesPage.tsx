import { useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit2, Trash2, MessageCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import { templatesApi } from '../../api/templates';
import type { WhatsAppTemplate } from '../../types';

const BLANK_FORM = { category: 'Leads', title: '', message: '', is_active: true };
const CATEGORIES = ['Leads', 'Follow-up', 'Reminder', 'Promotional'];
const VARIABLE_CHIPS = ['[Name]', '[EmailId]', '[Mobileno]', '[Companyname]', '[Whatsappno]', '[Address]', '[State]', '[City]', '[Pincode]', '[LeadFor]', '[Sender_Name]', '[Sender_MailId]', '[Sender_Mobileno]'];
const MAX_CHARS = 1024;

export default function WhatsAppTemplatesPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editItem, setEditItem] = useState<WhatsAppTemplate | null>(null);
  const [form, setForm] = useState(BLANK_FORM);
  const [page, setPage] = useState(0);
  const msgRef = useRef<HTMLTextAreaElement>(null);
  const limit = 20;

  const { data: templates, isLoading } = useQuery<WhatsAppTemplate[]>({
    queryKey: ['wa-templates'],
    queryFn: () => templatesApi.getWhatsAppTemplates(),
  });

  const createMutation = useMutation({
    mutationFn: (d: unknown) => templatesApi.createWhatsAppTemplate(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['wa-templates'] }); closeModal(); toast.success('Template created'); },
    onError: () => toast.error('Failed to create'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...d }: { id: string } & Record<string, unknown>) => templatesApi.updateWhatsAppTemplate(id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['wa-templates'] }); closeModal(); toast.success('Updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => templatesApi.deleteWhatsAppTemplate(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['wa-templates'] }); toast.success('Deleted'); },
    onError: () => toast.error('Delete failed'),
  });

  function openAdd() { setEditItem(null); setForm(BLANK_FORM); setShowModal(true); }
  function openEdit(item: WhatsAppTemplate) {
    setEditItem(item);
    setForm({ category: item.category, title: item.title, message: item.message, is_active: item.is_active });
    setShowModal(true);
  }
  function closeModal() { setShowModal(false); setEditItem(null); }

  function insertVariable(v: string) {
    const el = msgRef.current;
    if (!el) return;
    const start = el.selectionStart ?? form.message.length;
    const end = el.selectionEnd ?? form.message.length;
    const newMsg = form.message.slice(0, start) + v + form.message.slice(end);
    setForm(f => ({ ...f, message: newMsg }));
    setTimeout(() => { el.focus(); el.setSelectionRange(start + v.length, start + v.length); }, 0);
  }

  function handleSubmit() {
    if (!form.title.trim()) { toast.error('Title required'); return; }
    if (!form.message.trim()) { toast.error('Message required'); return; }
    const payload = { category: form.category, title: form.title.trim(), message: form.message, is_active: form.is_active };
    if (editItem) updateMutation.mutate({ id: editItem.id, ...payload });
    else createMutation.mutate(payload);
  }

  const items = templates ?? [];
  const pagedItems = items.slice(page * limit, (page + 1) * limit);
  const totalPages = Math.ceil(items.length / limit);

  const catColor: Record<string, string> = { 'Leads': 'var(--accent-blue)', 'Follow-up': 'var(--success)', 'Reminder': 'var(--warning)', 'Promotional': 'var(--accent-purple)' };

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <MessageCircle size={20} style={{ color: '#25D366' }} /> WhatsApp Templates
          </h1>
          <p className="page-subtitle">{items.length} templates</p>
        </div>
        <button className="btn btn-primary" onClick={openAdd}><Plus size={15} /> Add Template</button>
      </div>

      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['SR No', 'Category', 'Title', 'Message Preview', 'Status', 'Edit', 'Delete'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pagedItems.length === 0 ? (
                <tr><td colSpan={7} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No WhatsApp templates yet</td></tr>
              ) : pagedItems.map((item, idx) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{page * limit + idx + 1}</td>
                  <td style={{ padding: '10px 14px' }}>
                    <span style={{ padding: '3px 8px', borderRadius: 5, fontSize: 11, fontWeight: 700, background: (catColor[item.category] ?? 'var(--text-muted)') + '18', color: catColor[item.category] ?? 'var(--text-muted)', border: `1px solid ${catColor[item.category] ?? 'var(--border)'}44` }}>
                      {item.category}
                    </span>
                  </td>
                  <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.title}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)', maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.message}</td>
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
                      onClick={() => { if (confirm(`Delete "${item.title}"?`)) deleteMutation.mutate(item.id); }}>
                      <Trash2 size={14} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {totalPages > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 14, fontSize: 13, color: 'var(--text-secondary)' }}>
          <span>Showing {page * limit + 1}–{Math.min((page + 1) * limit, items.length)} of {items.length}</span>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className="btn btn-ghost btn-sm" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
            <button className="btn btn-ghost btn-sm" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
          </div>
        </div>
      )}

      {/* Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={closeModal}>
          <div className="modal" style={{ maxWidth: 560 }} onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">{editItem ? 'Edit WA Template' : 'Add WA Template'}</h2>
              <button className="modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-row">
                <div className="form-group">
                  <label>Category</label>
                  <select className="form-input" value={form.category} onChange={e => setForm(f => ({ ...f, category: e.target.value }))}>
                    {CATEGORIES.map(c => <option key={c}>{c}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Status</label>
                  <select className="form-input" value={form.is_active ? 'active' : 'inactive'} onChange={e => setForm(f => ({ ...f, is_active: e.target.value === 'active' }))}>
                    <option value="active">Active</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
              </div>
              <div className="form-group">
                <label>Title <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} placeholder="Template title" />
              </div>
              <div className="form-group">
                <label>Message <span style={{ color: 'var(--danger)' }}>*</span></label>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginBottom: 8 }}>
                  {VARIABLE_CHIPS.map(v => (
                    <button key={v} type="button"
                      style={{ padding: '2px 8px', borderRadius: 20, fontSize: 10.5, fontWeight: 600, background: 'rgba(37,211,102,0.1)', color: '#15803d', border: '1px solid rgba(37,211,102,0.3)', cursor: 'pointer', fontFamily: 'monospace' }}
                      onClick={() => insertVariable(v)}>
                      {v}
                    </button>
                  ))}
                </div>
                <textarea
                  ref={msgRef}
                  className="form-input"
                  rows={6}
                  maxLength={MAX_CHARS}
                  value={form.message}
                  onChange={e => setForm(f => ({ ...f, message: e.target.value }))}
                  placeholder="Hi [Name], ..."
                  style={{ resize: 'vertical' }}
                />
                <div style={{ textAlign: 'right', fontSize: 11.5, color: form.message.length > MAX_CHARS * 0.9 ? 'var(--warning)' : 'var(--text-muted)', marginTop: 4 }}>
                  {form.message.length}/{MAX_CHARS}
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-ghost" onClick={closeModal}>Cancel</button>
              <button className="btn btn-primary" disabled={createMutation.isPending || updateMutation.isPending} onClick={handleSubmit}>
                {editItem ? 'Save Changes' : 'Create Template'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
