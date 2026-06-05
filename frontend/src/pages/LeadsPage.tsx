import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Search, Plus, RefreshCw, AlertTriangle, Clock, Download
} from 'lucide-react';
import { useLeads, type LeadFilters } from '../hooks/useLeads';
import { leadsApi } from '../api/leads';
import { Badge } from '../components/UI/Badge';
import DataTable from '../components/UI/DataTable';
import { formatDistanceToNow } from 'date-fns';
import type { Lead } from '../types';
import toast from 'react-hot-toast';

const STAGES = ['New', 'Contacted', 'Interested', 'Negotiating', 'Closed Won', 'Closed Lost'];
const STATUSES = ['Active', 'Archived', 'Blacklisted', 'Terminated', 'Recycling'];

export default function LeadsPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<LeadFilters>({ page: 1, page_size: 25 });
  const [search, setSearch] = useState('');
  const { data, isLoading, isFetching, refetch } = useLeads({ ...filters, search: search || undefined });

  async function handleExport() {
    try {
      toast.loading('Preparing export...');
      const blob = await leadsApi.exportLeads({ ...filters, search: search || undefined });
      const url = URL.createObjectURL(blob as Blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `leads_export_${new Date().toISOString().split('T')[0]}.xlsx`;
      a.click();
      URL.revokeObjectURL(url);
      toast.dismiss();
      toast.success('Export downloaded!');
    } catch {
      toast.dismiss();
      toast.error('Export failed');
    }
  }

  const leads = data?.items ?? [];
  const total = data?.total ?? 0;

  function getRowClass(lead: Lead) {
    if (lead.paid_lead_flagged) return 'row-danger';
    if (lead.sla_breached) return 'row-warning';
    if (lead.status === 'Blacklisted') return 'row-muted';
    return '';
  }

  const columns = [
    {
      key: 'name',
      header: 'Lead',
      render: (lead: Lead) => (
        <div className="lead-cell">
          <div className="lead-avatar">
            {lead.first_name[0]}{lead.last_name?.[0] ?? ''}
          </div>
          <div>
            <div className="lead-name">{lead.first_name} {lead.last_name ?? ''}</div>
            <div className="lead-sub">{lead.email ?? '—'}</div>
          </div>
        </div>
      ),
    },
    {
      key: 'phone',
      header: 'Phone',
      render: (lead: Lead) => (
        <span className="mono-text">{lead.phone ?? '—'}</span>
      ),
    },
    {
      key: 'source',
      header: 'Source',
      render: (lead: Lead) => (
        <span className="source-tag">{lead.lead_source ?? '—'}</span>
      ),
    },
    {
      key: 'score',
      header: 'Score',
      render: (lead: Lead) => (
        <div className="score-cell">
          <div className={`score-bar score-bar--${lead.lead_score_tier ?? 'cold'}`}
            style={{ width: `${lead.lead_score}%` }} />
          <span className="score-value">{lead.lead_score}</span>
          <Badge type="tier" value={lead.lead_score_tier ?? 'cold'} />
        </div>
      ),
    },
    {
      key: 'stage',
      header: 'Stage',
      render: (lead: Lead) => <Badge type="stage" value={lead.pipeline_stage ?? 'New'} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (lead: Lead) => <Badge type="status" value={lead.status} />,
    },
    {
      key: 'sla',
      header: 'SLA',
      render: (lead: Lead) => {
        if (lead.paid_lead_flagged) return (
          <span className="flag-red"><AlertTriangle size={12} /> Overdue</span>
        );
        if (lead.sla_breached) return (
          <span className="flag-amber"><Clock size={12} /> Breached</span>
        );
        return <span className="flag-green">OK</span>;
      },
    },
    {
      key: 'created',
      header: 'Created',
      render: (lead: Lead) => (
        <span className="time-text">
          {formatDistanceToNow(new Date(lead.created_at), { addSuffix: true })}
        </span>
      ),
    },
  ];

  return (
    <div className="page-wrapper">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Leads</h1>
          <p className="page-subtitle">{total.toLocaleString()} total records</p>
        </div>
        <div className="page-actions">
          <button className="btn btn-ghost" onClick={() => refetch()}>
            <RefreshCw size={15} className={isFetching ? 'spin' : ''} />
            Refresh
          </button>
          <button className="btn btn-ghost" onClick={handleExport}>
            <Download size={15} /> Export
          </button>
          <button className="btn btn-primary" onClick={() => navigate('/contacts/new')}>
            <Plus size={15} /> Add Contact
          </button>
        </div>
      </div>

      {/* Filters Bar */}
      <div className="filters-bar">
        <div className="search-wrap">
          <Search size={15} className="search-icon" />
          <input
            className="search-input"
            placeholder="Search name, email, phone…"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>

        <select
          className="filter-select"
          value={filters.stage ?? ''}
          onChange={e => setFilters(f => ({ ...f, stage: e.target.value || undefined, page: 1 }))}
        >
          <option value="">All Stages</option>
          {STAGES.map(s => <option key={s} value={s}>{s}</option>)}
        </select>

        <select
          className="filter-select"
          value={filters.status ?? ''}
          onChange={e => setFilters(f => ({ ...f, status: e.target.value || undefined, page: 1 }))}
        >
          <option value="">All Statuses</option>
          {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
        </select>

        <select
          className="filter-select"
          value={filters.lead_type ?? ''}
          onChange={e => setFilters(f => ({ ...f, lead_type: e.target.value || undefined, page: 1 }))}
        >
          <option value="">All Types</option>
          <option value="paid">Paid</option>
          <option value="self_sourced">Self Sourced</option>
        </select>

        <select
          className="filter-select"
          value={filters.score_tier ?? ''}
          onChange={e => setFilters(f => ({ ...f, score_tier: e.target.value || undefined, page: 1 }))}
        >
          <option value="">All Tiers</option>
          <option value="hot">🔥 Hot</option>
          <option value="warm">🌤 Warm</option>
          <option value="cold">❄️ Cold</option>
        </select>

        <label className="filter-toggle">
          <input
            type="checkbox"
            checked={filters.sla_breached ?? false}
            onChange={e => setFilters(f => ({ ...f, sla_breached: e.target.checked || undefined, page: 1 }))}
          />
          <span>SLA Breached</span>
        </label>
      </div>

      {/* Table */}
      <DataTable
        columns={columns}
        data={leads}
        loading={isLoading}
        rowKey={(lead: Lead) => lead.id}
        onRowClick={(lead: Lead) => navigate(`/leads/${lead.id}`)}
        rowClassName={getRowClass}
        emptyText="No leads match your filters"
      />

      {/* Pagination */}
      {total > 0 && (
        <div className="pagination">
          <span className="pagination-info">
            Showing {((filters.page! - 1) * filters.page_size!) + 1}–
            {Math.min(filters.page! * filters.page_size!, total)} of {total}
          </span>
          <div className="pagination-controls">
            <button
              className="btn btn-ghost btn-sm"
              disabled={filters.page === 1}
              onClick={() => setFilters(f => ({ ...f, page: (f.page ?? 1) - 1 }))}
            >← Prev</button>
            <span className="page-num">Page {filters.page}</span>
            <button
              className="btn btn-ghost btn-sm"
              disabled={filters.page! * filters.page_size! >= total}
              onClick={() => setFilters(f => ({ ...f, page: (f.page ?? 1) + 1 }))}
            >Next →</button>
          </div>
        </div>
      )}
    </div>
  );
}
