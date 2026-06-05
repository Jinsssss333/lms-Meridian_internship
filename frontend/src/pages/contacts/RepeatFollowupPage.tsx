import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Search, RefreshCw } from 'lucide-react';
import { contactsApi } from '../../api/contacts';
import { usersApi } from '../../api/users';
import { masterApi } from '../../api/master';
import type { Contact, User, LeadSource, LeadFor } from '../../types';

export default function RepeatFollowupPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const limit = 20;

  const { data, isLoading } = useQuery<{ items: (Contact & { next_followup_date?: string; next_followup_time?: string; total_followup?: number; is_overdue?: boolean; allocated_to_name?: string })[]; total: number }>({
    queryKey: ['repeat-followups', search, page],
    queryFn: () => contactsApi.getRepeatFollowups({ search, skip: page * limit, limit }),
  });

  const { data: agents } = useQuery<User[]>({
    queryKey: ['agents'],
    queryFn: () => usersApi.getAgents(),
  });

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / limit);

  const agentMap = Object.fromEntries((agents ?? []).map(a => [a.id, `${a.first_name} ${a.last_name ?? ''}`.trim()]));

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <RefreshCw size={20} style={{ color: 'var(--accent-blue)' }} /> Repeat Follow-up
          </h1>
          <p className="page-subtitle">{total} contacts</p>
        </div>
      </div>

      {/* Search */}
      <div style={{ marginBottom: 16 }}>
        <div style={{ position: 'relative', maxWidth: 340 }}>
          <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
          <input className="form-input" style={{ paddingLeft: 32 }} placeholder="Search..." value={search}
            onChange={e => { setSearch(e.target.value); setPage(0); }} />
        </div>
      </div>

      {/* Overdue legend */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 12, fontSize: 12, color: 'var(--text-muted)' }}>
        <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--danger)', display: 'inline-block' }} />
        Overdue follow-up
      </div>

      {/* Table */}
      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['SR No', 'Next FU Date', 'Next FU Time', 'Company', 'Person Name', 'Allocated To', 'Mobile No', 'Total Followup'].map(h => (
                  <th key={h} style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', whiteSpace: 'nowrap' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={8} style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>No repeat followups found</td></tr>
              ) : items.map((item, idx) => (
                <tr key={item.id}
                  style={{ borderBottom: '1px solid var(--border)', cursor: 'pointer', transition: 'background 0.15s' }}
                  onClick={() => navigate(`/leads/${item.id}/followup`)}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <td style={{ padding: '10px 14px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      {item.is_overdue && (
                        <span style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--danger)', display: 'inline-block', flexShrink: 0 }} title="Overdue" />
                      )}
                      <span style={{ color: 'var(--text-muted)' }}>{page * limit + idx + 1}</span>
                    </div>
                  </td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.next_followup_date ?? '—'}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.next_followup_time ?? '—'}</td>
                  <td style={{ padding: '10px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.company_name || '—'}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-primary)' }}>{item.contact_person}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)' }}>{item.allocated_to_name ?? (agentMap[item.allocated_to_id ?? ''] ?? item.allocated_to_id) ?? '—'}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{item.mobile}</td>
                  <td style={{ padding: '10px 14px', color: 'var(--text-muted)', textAlign: 'center' }}>{item.total_followup ?? 0}</td>
                </tr>
              ))}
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
