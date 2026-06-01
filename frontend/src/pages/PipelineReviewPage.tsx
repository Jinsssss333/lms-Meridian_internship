import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import { GitMerge, X, Inbox, CheckCircle, AlertCircle, BarChart2 } from 'lucide-react';
import toast from 'react-hot-toast';
import type { FuzzyMatchReview } from '../types';

type PipelineTab = 'fuzzy' | 'enrichment' | 'stats';

interface PipelineStats {
  raw: number; cleaning: number; enrichment_needed: number;
  fuzzy_flagged: number; ready: number; assigned: number; rejected: number;
}

export default function PipelineReviewPage() {
  const [tab, setTab] = useState<PipelineTab>('fuzzy');
  const qc = useQueryClient();

  const { data: fuzzyData, isLoading: fuzzyLoading } = useQuery<FuzzyMatchReview[]>({
    queryKey: ['pipeline', 'fuzzy-review'],
    queryFn: () => apiClient.get('/pipeline/fuzzy-review').then(r => r.data),
  });

  const { data: enrichmentData, isLoading: enrichLoading } = useQuery<{ id: string; missing_fields: string[]; lead_id: string }[]>({
    queryKey: ['pipeline', 'enrichment'],
    queryFn: () => apiClient.get('/pipeline/enrichment-queue').then(r => r.data),
  });

  const { data: stats } = useQuery<PipelineStats>({
    queryKey: ['pipeline', 'stats'],
    queryFn: () => apiClient.get('/pipeline/stats').then(r => r.data),
    staleTime: 30_000,
  });

  const mergeMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/pipeline/fuzzy-review/${id}/merge`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['pipeline'] }); toast.success('Leads merged'); },
    onError: () => toast.error('Merge failed'),
  });

  const dismissMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/pipeline/fuzzy-review/${id}/dismiss`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['pipeline'] }); toast.success('Dismissed'); },
    onError: () => toast.error('Dismiss failed'),
  });

  const STAT_LABELS: Record<keyof PipelineStats, { label: string; color: string }> = {
    raw: { label: 'Raw Intake', color: '#94a3b8' },
    cleaning: { label: 'Cleaning', color: '#6366f1' },
    enrichment_needed: { label: 'Needs Enrichment', color: '#f59e0b' },
    fuzzy_flagged: { label: 'Fuzzy Flagged', color: '#8b5cf6' },
    ready: { label: 'Ready', color: '#10b981' },
    assigned: { label: 'Assigned', color: '#06b6d4' },
    rejected: { label: 'Rejected', color: '#ef4444' },
  };

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title">Pipeline Review</h1>
          <p className="page-subtitle">Fuzzy match review · Enrichment queue · Pipeline stats</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="report-tabs">
        <button className={`report-tab ${tab === 'fuzzy' ? 'report-tab--active' : ''}`} onClick={() => setTab('fuzzy')}>
          <GitMerge size={14} /> Fuzzy Review {fuzzyData?.length ? `(${fuzzyData.length})` : ''}
        </button>
        <button className={`report-tab ${tab === 'enrichment' ? 'report-tab--active' : ''}`} onClick={() => setTab('enrichment')}>
          <Inbox size={14} /> Enrichment Queue {enrichmentData?.length ? `(${enrichmentData.length})` : ''}
        </button>
        <button className={`report-tab ${tab === 'stats' ? 'report-tab--active' : ''}`} onClick={() => setTab('stats')}>
          <BarChart2 size={14} /> Pipeline Stats
        </button>
      </div>

      {/* Fuzzy Review */}
      {tab === 'fuzzy' && (
        <div className="report-content">
          <div className="report-section-note">
            Leads flagged at ≥90% Levenshtein similarity on name + phone. Review each pair and merge or dismiss.
          </div>
          {fuzzyLoading ? <div className="skeleton-rows" /> :
            (fuzzyData ?? []).length === 0 ? (
              <div className="empty-state">
                <CheckCircle size={40} className="text-success" />
                <p>No pending fuzzy matches</p>
              </div>
            ) : (
              <div className="fuzzy-list">
                {(fuzzyData ?? []).map(pair => (
                  <div key={pair.id} className="fuzzy-card">
                    <div className="fuzzy-header">
                      <span className="match-score">
                        {pair.match_score.toFixed(0)}% match
                      </span>
                      <div className="fuzzy-actions">
                        <button
                          className="btn btn-sm btn-danger"
                          onClick={() => mergeMutation.mutate(pair.id)}
                          disabled={mergeMutation.isPending}
                        >
                          <GitMerge size={13} /> Merge
                        </button>
                        <button
                          className="btn btn-sm btn-ghost"
                          onClick={() => dismissMutation.mutate(pair.id)}
                          disabled={dismissMutation.isPending}
                        >
                          <X size={13} /> Dismiss
                        </button>
                      </div>
                    </div>
                    <div className="fuzzy-pair">
                      <div className="fuzzy-lead">
                        <span className="fuzzy-label">Lead A</span>
                        <code className="fuzzy-id">{pair.lead_id_a.slice(0, 12)}…</code>
                      </div>
                      <div className="fuzzy-vs">vs</div>
                      <div className="fuzzy-lead">
                        <span className="fuzzy-label">Lead B</span>
                        <code className="fuzzy-id">{pair.lead_id_b.slice(0, 12)}…</code>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
        </div>
      )}

      {/* Enrichment Queue */}
      {tab === 'enrichment' && (
        <div className="report-content">
          <div className="report-section-note">
            Incomplete leads parked here — not in main queue, not discarded. Awaiting missing data.
          </div>
          {enrichLoading ? <div className="skeleton-rows" /> : (
            <table className="report-table">
              <thead>
                <tr>
                  <th>Lead ID</th>
                  <th>Missing Fields</th>
                </tr>
              </thead>
              <tbody>
                {(enrichmentData ?? []).length === 0 ? (
                  <tr><td colSpan={2} className="table-empty">✅ Enrichment queue empty</td></tr>
                ) : (
                  (enrichmentData ?? []).map(item => (
                    <tr key={item.id}>
                      <td><code>{item.lead_id.slice(0, 12)}…</code></td>
                      <td>
                        <div className="missing-fields">
                          {item.missing_fields.map(f => (
                            <span key={f} className="missing-tag">{f}</span>
                          ))}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Pipeline Stats */}
      {tab === 'stats' && stats && (
        <div className="report-content">
          <div className="pipeline-stats-grid">
            {(Object.keys(STAT_LABELS) as (keyof PipelineStats)[]).map(key => (
              <div key={key} className="pipeline-stat-card" style={{ borderColor: STAT_LABELS[key].color }}>
                <div className="pipeline-stat-value" style={{ color: STAT_LABELS[key].color }}>
                  {(stats[key] ?? 0).toLocaleString()}
                </div>
                <div className="pipeline-stat-label">{STAT_LABELS[key].label}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
