import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { Search, Send, AlertTriangle, X } from 'lucide-react';
import { contactsApi } from '../../api/contacts';
import { templatesApi } from '../../api/templates';
import type { Contact, EmailTemplate, WhatsAppTemplate } from '../../types';
import toast from 'react-hot-toast';
import { apiClient } from '../../api/client';

type SendMode = 'whatsapp' | 'email' | null;

export default function BulkFollowupPage() {
  const [page, setPage] = useState(0);
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [sendMode, setSendMode] = useState<SendMode>(null);
  const [templateId, setTemplateId] = useState('');
  const [sending, setSending] = useState(false);
  const limit = 20;

  const { data, isLoading } = useQuery<{ items: Contact[]; total: number }>({
    queryKey: ['bulk-followups', page, search],
    queryFn: () => contactsApi.getBulkFollowups({ skip: page * limit, limit, search: search || undefined }),
  });

  const { data: emailTemplates } = useQuery<EmailTemplate[]>({
    queryKey: ['email-templates'],
    queryFn: () => templatesApi.getEmailTemplates(),
    enabled: sendMode === 'email',
  });

  const { data: waTemplates } = useQuery<WhatsAppTemplate[]>({
    queryKey: ['wa-templates'],
    queryFn: () => templatesApi.getWhatsAppTemplates(),
    enabled: sendMode === 'whatsapp',
  });

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / limit);

  const allSelected = items.length > 0 && items.every(i => selected.has(i.id));
  const selectedItems = items.filter(i => selected.has(i.id));
  const optedOutSelected = selectedItems.filter(i => i.opted_out);
  const validSelected = selectedItems.filter(i => !i.opted_out);

  function toggleAll() {
    if (allSelected) {
      const next = new Set(selected);
      items.forEach(i => next.delete(i.id));
      setSelected(next);
    } else {
      const next = new Set(selected);
      items.forEach(i => next.add(i.id));
      setSelected(next);
    }
  }

  function toggleOne(id: string) {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id); else next.add(id);
    setSelected(next);
  }

  async function handleSend() {
    if (!templateId) { toast.error('Please select a template'); return; }
    if (validSelected.length === 0) { toast.error('No valid contacts selected (all may be opted out)'); return; }

    setSending(true);
    try {
      const ids = validSelected.map(i => i.id);
      if (sendMode === 'whatsapp') {
        await apiClient.post('/contacts/bulk-send/whatsapp', { contact_ids: ids, template_id: templateId });
      } else {
        await apiClient.post('/contacts/bulk-send/email', { contact_ids: ids, template_id: templateId });
      }
      toast.success(`Sent ${sendMode === 'whatsapp' ? 'WhatsApp' : 'Email'} to ${ids.length} contacts`);
      setSendMode(null);
      setTemplateId('');
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'Bulk send failed';
      toast.error(typeof msg === 'string' ? msg : 'Bulk send failed');
    } finally {
      setSending(false);
    }
  }

  const currentTemplates = sendMode === 'whatsapp' ? (waTemplates ?? []) : (emailTemplates ?? []);

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Send size={20} style={{ color: 'var(--accent-purple)' }} /> Fresh Bulk Follow-up
          </h1>
          <p className="page-subtitle">{total} contacts · {selected.size} selected</p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button
            className="btn btn-ghost"
            onClick={() => { setSendMode('whatsapp'); setTemplateId(''); }}
            disabled={selected.size === 0}
            style={{ display: 'flex', alignItems: 'center', gap: 6 }}
          >
            <Send size={14} /> Send WhatsApp Template
          </button>
          <button
            className="btn btn-primary"
            onClick={() => { setSendMode('email'); setTemplateId(''); }}
            disabled={selected.size === 0}
            style={{ display: 'flex', alignItems: 'center', gap: 6 }}
          >
            <Send size={14} /> Send Email Template
          </button>
        </div>
      </div>

      {/* Search */}
      <div style={{ marginBottom: 16 }}>
        <div style={{ position: 'relative', maxWidth: 340 }}>
          <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
          <input
            className="form-input"
            style={{ paddingLeft: 32 }}
            placeholder="Search contacts..."
            value={search}
            onChange={e => { setSearch(e.target.value); setPage(0); }}
          />
        </div>
      </div>

      {/* Opted-out warning */}
      {optedOutSelected.length > 0 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 14px', borderRadius: 10, background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.3)', marginBottom: 16, color: '#b45309', fontSize: 13, fontWeight: 500 }}>
          <AlertTriangle size={16} style={{ color: '#f59e0b', flexShrink: 0 }} />
          {optedOutSelected.length} selected contact(s) have opted out. They will be excluded from bulk sends. {validSelected.length} will receive the message.
        </div>
      )}

      {/* Table */}
      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                <th style={{ padding: '11px 14px', width: 40 }}>
                  <input type="checkbox" checked={allSelected} onChange={toggleAll} style={{ cursor: 'pointer' }} />
                </th>
                {['SR No', 'Company Name', 'Person Name', 'Mobile', 'Lead Status', 'Opted Out'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', whiteSpace: 'nowrap' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={7} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No contacts found</td></tr>
              ) : items.map((item, idx) => {
                const isChecked = selected.has(item.id);
                return (
                  <tr key={item.id}
                    style={{ borderBottom: '1px solid var(--border)', background: isChecked ? 'rgba(99,102,241,0.05)' : 'transparent', transition: 'background 0.15s', cursor: 'pointer', opacity: item.opted_out ? 0.6 : 1 }}
                    onClick={() => toggleOne(item.id)}>
                    <td style={{ padding: '10px 14px' }}>
                      <input type="checkbox" checked={isChecked} onChange={() => toggleOne(item.id)} onClick={e => e.stopPropagation()} style={{ cursor: 'pointer' }} />
                    </td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{page * limit + idx + 1}</td>
                    <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.company_name || '—'}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-primary)' }}>{item.contact_person}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{item.mobile}</td>
                    <td style={{ padding: '10px 14px' }}>
                      <span style={{ padding: '3px 8px', borderRadius: 6, fontSize: 12, fontWeight: 600, background: 'var(--bg-input)', color: 'var(--text-secondary)' }}>{item.lead_status}</span>
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      {item.opted_out ? (
                        <span style={{ color: 'var(--warning)', fontWeight: 700, fontSize: 12 }}>⚠ Opted Out</span>
                      ) : (
                        <span style={{ color: 'var(--success)', fontSize: 12 }}>✓ Active</span>
                      )}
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

      {/* ─── Template Picker Modal ─── */}
      {sendMode && (
        <>
          <div
            style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)', zIndex: 400, backdropFilter: 'blur(4px)' }}
            onClick={() => setSendMode(null)}
          />
          <div style={{
            position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%, -50%)',
            background: 'var(--bg-surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius-lg)',
            boxShadow: 'var(--shadow-xl)', width: '100%', maxWidth: 500, zIndex: 401, overflow: 'hidden',
          }}>
            <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'var(--bg-card)' }}>
              <div>
                <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>
                  Send {sendMode === 'whatsapp' ? 'WhatsApp' : 'Email'} Template
                </h3>
                <p style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>
                  Will send to {validSelected.length} contacts (opted-out excluded)
                </p>
              </div>
              <button className="btn btn-ghost btn-icon" onClick={() => setSendMode(null)} type="button">
                <X size={16} />
              </button>
            </div>

            <div style={{ padding: 24 }}>
              <div className="form-group">
                <label>Select Template <span style={{ color: 'var(--danger)' }}>*</span></label>
                <select
                  className="form-input"
                  value={templateId}
                  onChange={e => setTemplateId(e.target.value)}
                >
                  <option value="">— Choose a template —</option>
                  {currentTemplates.map(t => (
                    <option key={t.id} value={t.id}>{t.title}</option>
                  ))}
                </select>
                {currentTemplates.length === 0 && (
                  <p style={{ fontSize: 12, color: 'var(--warning)', marginTop: 4 }}>
                    No {sendMode} templates found. Create one in the Templates section.
                  </p>
                )}
              </div>

              {templateId && (
                <div style={{ marginTop: 12, padding: 12, background: 'var(--bg-input)', borderRadius: 8, border: '1px solid var(--border)', fontSize: 13, color: 'var(--text-secondary)' }}>
                  <strong>Preview:</strong>{' '}
                  {currentTemplates.find(t => t.id === templateId) ? (
                    'body_html' in currentTemplates.find(t => t.id === templateId)!
                      ? (currentTemplates.find(t => t.id === templateId) as EmailTemplate).body_html?.replace(/<[^>]*>/g, '')
                      : (currentTemplates.find(t => t.id === templateId) as WhatsAppTemplate).message
                  ) : 'No preview available'}
                </div>
              )}
            </div>

            <div style={{ padding: '16px 24px', borderTop: '1px solid var(--border)', display: 'flex', justifyContent: 'flex-end', gap: 12, background: 'var(--bg-card)' }}>
              <button type="button" className="btn btn-ghost" onClick={() => setSendMode(null)}>Cancel</button>
              <button
                type="button"
                className="btn btn-primary"
                disabled={!templateId || sending || validSelected.length === 0}
                onClick={handleSend}
              >
                {sending ? 'Sending...' : `Send to ${validSelected.length} Contacts`}
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
