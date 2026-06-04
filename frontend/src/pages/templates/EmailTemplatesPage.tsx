import { useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit2, Trash2, Mail, Eye } from 'lucide-react';
import toast from 'react-hot-toast';
import { templatesApi } from '../../api/templates';
import type { EmailTemplate } from '../../types';

const BLANK_FORM = { title: '', subject: '', body_html: '', is_active: true };

const VARIABLE_CHIPS = ['[Name]', '[Email]', '[Mobile]', '[CompanyName]', '[LeadFor]', '[Sender_Name]', '[Sender_Mail]', '[Sender_Mobile]'];

export default function EmailTemplatesPage() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [editItem, setEditItem] = useState<EmailTemplate | null>(null);
  const [form, setForm] = useState(BLANK_FORM);
  const bodyRef = useRef<HTMLTextAreaElement>(null);

  const { data: templates, isLoading } = useQuery<EmailTemplate[]>({
    queryKey: ['email-templates'],
    queryFn: () => templatesApi.getEmailTemplates(),
  });

  const createMutation = useMutation({
    mutationFn: (d: unknown) => templatesApi.createEmailTemplate(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['email-templates'] }); closeModal(); toast.success('Template created'); },
    onError: () => toast.error('Failed to create'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, ...d }: { id: string } & Record<string, unknown>) => templatesApi.updateEmailTemplate(id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['email-templates'] }); closeModal(); toast.success('Updated'); },
    onError: () => toast.error('Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => templatesApi.deleteEmailTemplate(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['email-templates'] }); toast.success('Deleted'); },
    onError: () => toast.error('Delete failed'),
  });

  function openAdd() { setEditItem(null); setForm(BLANK_FORM); setShowModal(true); }
  function openEdit(item: EmailTemplate) {
    setEditItem(item);
    setForm({ title: item.title, subject: item.subject, body_html: item.body_html, is_active: item.is_active });
    setShowModal(true);
  }
  function closeModal() { setShowModal(false); setEditItem(null); setShowPreview(false); }

  function insertVariable(v: string) {
    const el = bodyRef.current;
    if (!el) return;
    const start = el.selectionStart ?? form.body_html.length;
    const end = el.selectionEnd ?? form.body_html.length;
    const newBody = form.body_html.slice(0, start) + v + form.body_html.slice(end);
    setForm(f => ({ ...f, body_html: newBody }));
    setTimeout(() => { el.focus(); el.setSelectionRange(start + v.length, start + v.length); }, 0);
  }

  function handleSubmit() {
    if (!form.title.trim()) { toast.error('Title required'); return; }
    if (!form.subject.trim()) { toast.error('Subject required'); return; }
    const payload = { title: form.title.trim(), subject: form.subject.trim(), body_html: form.body_html, is_active: form.is_active };
    if (editItem) updateMutation.mutate({ id: editItem.id, ...payload });
    else createMutation.mutate(payload);
  }

  const items = templates ?? [];

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Mail size={20} style={{ color: 'var(--accent-blue)' }} /> Email Templates
          </h1>
          <p className="page-subtitle">{items.length} templates</p>
        </div>
        <button className="btn btn-primary" onClick={openAdd}><Plus size={15} /> Add Template</button>
      </div>

      {isLoading ? (
        <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
      ) : items.length === 0 ? (
        <div className="glass-card-static" style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>No email templates yet. Create your first one!</div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 16 }}>
          {items.map(item => (
            <div key={item.id} className="glass-card-static" style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 14, color: 'var(--text-primary)' }}>{item.title}</div>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>Subject: {item.subject}</div>
                </div>
                <span className={`status-dot ${item.is_active ? 'status-dot--active' : 'status-dot--inactive'}`} style={{ flexShrink: 0 }}>
                  {item.is_active ? 'Active' : 'Inactive'}
                </span>
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', lineHeight: 1.6, flex: 1 }}>
                {item.body_html.replace(/<[^>]+>/g, ' ').trim() || 'No content'}
              </div>
              <div style={{ display: 'flex', gap: 8, borderTop: '1px solid var(--border)', paddingTop: 10, marginTop: 2 }}>
                <button className="btn btn-ghost btn-sm" onClick={() => openEdit(item)} style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 4 }}>
                  <Edit2 size={13} /> Edit
                </button>
                <button className="btn btn-ghost btn-sm" style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 4, color: 'var(--danger)' }}
                  onClick={() => { if (confirm(`Delete "${item.title}"?`)) deleteMutation.mutate(item.id); }}>
                  <Trash2 size={13} /> Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={closeModal}>
          <div className="modal" style={{ maxWidth: 600, maxHeight: '90vh', overflowY: 'auto' }} onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 className="modal-title">{editItem ? 'Edit Email Template' : 'Add Email Template'}</h2>
              <button className="modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Template Title <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} placeholder="e.g. Welcome Email" />
              </div>
              <div className="form-group">
                <label>Subject Line <span style={{ color: 'var(--danger)' }}>*</span></label>
                <input className="form-input" value={form.subject} onChange={e => setForm(f => ({ ...f, subject: e.target.value }))} placeholder="Email subject..." />
              </div>
              <div className="form-group">
                <label>Body (HTML)</label>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
                  {VARIABLE_CHIPS.map(v => (
                    <button key={v} type="button"
                      style={{ padding: '3px 9px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: 'rgba(99,102,241,0.1)', color: 'var(--accent-purple)', border: '1px solid rgba(99,102,241,0.25)', cursor: 'pointer', fontFamily: 'monospace' }}
                      onClick={() => insertVariable(v)}>
                      {v}
                    </button>
                  ))}
                </div>
                <textarea
                  ref={bodyRef}
                  className="form-input"
                  rows={8}
                  value={form.body_html}
                  onChange={e => setForm(f => ({ ...f, body_html: e.target.value }))}
                  placeholder="<p>Dear [Name],</p>..."
                  style={{ resize: 'vertical', fontFamily: 'monospace', fontSize: 12.5 }}
                />
              </div>
              <div className="form-group">
                <label>Status</label>
                <select className="form-input" value={form.is_active ? 'active' : 'inactive'} onChange={e => setForm(f => ({ ...f, is_active: e.target.value === 'active' }))}>
                  <option value="active">Active</option>
                  <option value="inactive">Inactive</option>
                </select>
              </div>

              {/* Preview */}
              <div style={{ marginTop: 8 }}>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowPreview(p => !p)} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Eye size={13} /> {showPreview ? 'Hide Preview' : 'Show Preview'}
                </button>
                {showPreview && (
                  <div style={{ marginTop: 10, padding: 16, border: '1px solid var(--border)', borderRadius: 10, background: 'var(--bg-input)', minHeight: 80 }}>
                    <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6, textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>Preview</div>
                    <div dangerouslySetInnerHTML={{ __html: form.body_html || '<em style="color:#aaa">No content</em>' }} />
                  </div>
                )}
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
