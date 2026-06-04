import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Send, AlertTriangle } from 'lucide-react';
import { contactsApi } from '../../api/contacts';
import type { Contact } from '../../types';

export default function BulkFollowupPage() {
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const limit = 20;

  const { data, isLoading } = useQuery<{ items: Contact[]; total: number }>({
    queryKey: ['bulk-followups', page],
    queryFn: () => contactsApi.getBulkFollowups({ skip: page * limit, limit }),
  });

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / limit);

  const allSelected = items.length > 0 && items.every(i => selected.has(i.id));
  const optedOutSelected = items.filter(i => selected.has(i.id) && i.opted_out);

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

  function handleSendWhatsApp() {
    if (selected.size === 0) { alert('No contacts selected'); return; }
    alert(`Sending WhatsApp template to ${selected.size} contacts`);
  }

  function handleSendEmail() {
    if (selected.size === 0) { alert('No contacts selected'); return; }
    alert(`Sending Email template to ${selected.size} contacts`);
  }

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
          <button className="btn btn-ghost" onClick={handleSendWhatsApp} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Send size={14} /> Send WhatsApp Template
          </button>
          <button className="btn btn-primary" onClick={handleSendEmail} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Send size={14} /> Send Email Template
          </button>
        </div>
      </div>

      {/* Opted-out warning */}
      {optedOutSelected.length > 0 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 14px', borderRadius: 10, background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.3)', marginBottom: 16, color: '#b45309', fontSize: 13, fontWeight: 500 }}>
          <AlertTriangle size={16} style={{ color: '#f59e0b', flexShrink: 0 }} />
          {optedOutSelected.length} selected contact(s) have opted out of communications. They will be excluded from bulk sends.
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
                {['SR No', 'Company Name', 'Person Name', 'Mobile', 'Lead For', 'Lead Source', 'Lead Status', 'Opted Out'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', whiteSpace: 'nowrap' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={9} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No contacts found</td></tr>
              ) : items.map((item, idx) => {
                const isChecked = selected.has(item.id);
                return (
                  <tr key={item.id}
                    style={{ borderBottom: '1px solid var(--border)', background: isChecked ? 'rgba(99,102,241,0.05)' : 'transparent', transition: 'background 0.15s', cursor: 'pointer' }}
                    onClick={() => toggleOne(item.id)}>
                    <td style={{ padding: '10px 14px' }}>
                      <input type="checkbox" checked={isChecked} onChange={() => toggleOne(item.id)} onClick={e => e.stopPropagation()} style={{ cursor: 'pointer' }} />
                    </td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-muted)' }}>{page * limit + idx + 1}</td>
                    <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.company_name || '—'}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-primary)' }}>{item.contact_person}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{item.mobile}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.lead_for_id ?? '—'}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.lead_source_id ?? '—'}</td>
                    <td style={{ padding: '10px 14px' }}>
                      <span style={{ padding: '3px 8px', borderRadius: 6, fontSize: 12, fontWeight: 600, background: 'var(--bg-input)', color: 'var(--text-secondary)' }}>{item.lead_status}</span>
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      {item.opted_out ? (
                        <span style={{ color: 'var(--warning)', fontWeight: 700, fontSize: 12 }}>⚠ Opted Out</span>
                      ) : (
                        <span style={{ color: 'var(--success)', fontSize: 12 }}>✓</span>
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
    </div>
  );
}
