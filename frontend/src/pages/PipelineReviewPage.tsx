import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import { GitMerge, X, Inbox, CheckCircle, BarChart2, Activity, Zap, Check, AlertTriangle } from 'lucide-react';
import toast from 'react-hot-toast';
import StatCard from '../components/UI/StatCard';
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
    queryFn: () => apiClient.get('/pipeline/fuzzy-review').then(r => r.data.items),
  });

  const { data: enrichmentData, isLoading: enrichLoading } = useQuery<{ id: string; missing_fields: string[]; lead_id: string }[]>({
    queryKey: ['pipeline', 'enrichment'],
    queryFn: () => apiClient.get('/pipeline/enrichment-queue').then(r => r.data.items),
  });

  const { data: stats } = useQuery<PipelineStats>({
    queryKey: ['pipeline', 'stats'],
    queryFn: () => apiClient.get('/pipeline/stats').then(r => ({
      raw: r.data.pipeline_status_breakdown?.raw || 0,
      cleaning: r.data.pipeline_status_breakdown?.cleaning || 0,
      enrichment_needed: r.data.pipeline_status_breakdown?.enrichment_needed || 0,
      fuzzy_flagged: r.data.pipeline_status_breakdown?.fuzzy_flagged || 0,
      ready: r.data.pipeline_status_breakdown?.ready || 0,
      assigned: r.data.pipeline_status_breakdown?.assigned || 0,
      rejected: r.data.pipeline_status_breakdown?.rejected || 0,
    })),
    staleTime: 30_000,
  });

  const mergeMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/pipeline/fuzzy-review/${id}/merge`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['pipeline'] }); toast.success('Leads merged successfully'); },
    onError: () => toast.error('Merge failed. Please try again.'),
  });

  const dismissMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/pipeline/fuzzy-review/${id}/dismiss`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['pipeline'] }); toast.success('Match dismissed'); },
    onError: () => toast.error('Dismiss failed'),
  });

  const STAT_LABELS: Record<keyof PipelineStats, { label: string; gradient: string; icon: any }> = {
    raw: { label: 'Raw Intake', gradient: 'linear-gradient(135deg, #94a3b8 0%, #64748b 100%)', icon: <Inbox size={18} color="var(--text-primary)" /> },
    cleaning: { label: 'Cleaning', gradient: 'var(--grad-primary)', icon: <Activity size={18} color="var(--text-primary)" /> },
    enrichment_needed: { label: 'Needs Enrichment', gradient: 'var(--grad-warning)', icon: <AlertTriangle size={18} color="var(--text-primary)" /> },
    fuzzy_flagged: { label: 'Fuzzy Flagged', gradient: 'linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%)', icon: <GitMerge size={18} color="var(--text-primary)" /> },
    ready: { label: 'Ready for Routing', gradient: 'var(--grad-success)', icon: <Zap size={18} color="var(--text-primary)" /> },
    assigned: { label: 'Assigned', gradient: 'var(--grad-secondary)', icon: <Check size={18} color="var(--text-primary)" /> },
    rejected: { label: 'Rejected', gradient: 'var(--grad-danger)', icon: <X size={18} color="var(--text-primary)" /> },
  };

  return (
    <div className="page-wrapper animate-fade-in" style={{ padding: '32px 40px' }}>
      <div style={{ marginBottom: 32, display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between' }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.02em', color: 'var(--text-primary)', marginBottom: 6 }}>
            Pipeline Review
          </h1>
          <p style={{ fontSize: 14, color: 'var(--text-secondary)' }}>
            Manage fuzzy matches, enrich parked leads, and monitor global pipeline health.
          </p>
        </div>
      </div>

      {/* Modern Tabs */}
      <div style={{
        display: 'flex', gap: 12, marginBottom: 32,
        borderBottom: '1px solid var(--border)', paddingBottom: 16
      }}>
        {[
          { id: 'fuzzy', label: 'Fuzzy Matches', icon: GitMerge, count: fuzzyData?.length },
          { id: 'enrichment', label: 'Enrichment Queue', icon: Inbox, count: enrichmentData?.length },
          { id: 'stats', label: 'Global Stats', icon: BarChart2 }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as PipelineTab)}
            style={{
              display: 'flex', alignItems: 'center', gap: 8,
              padding: '10px 20px', borderRadius: 'var(--radius-full)',
              fontSize: 14, fontWeight: 600, cursor: 'pointer',
              background: tab === t.id ? 'var(--bg-card-hover)' : 'transparent',
              color: tab === t.id ? 'var(--accent-primary)' : 'var(--text-secondary)',
              border: `1px solid ${tab === t.id ? 'var(--border-strong)' : 'transparent'}`,
              transition: 'all 0.2s'
            }}
          >
            <t.icon size={16} />
            {t.label}
            {t.count ? (
              <span style={{
                background: tab === t.id ? 'var(--accent-primary)' : 'var(--border-strong)',
                color: 'var(--text-primary)', padding: '2px 8px', borderRadius: 99, fontSize: 11, marginLeft: 4
              }}>
                {t.count}
              </span>
            ) : null}
          </button>
        ))}
      </div>

      {/* Fuzzy Review Tab */}
      {tab === 'fuzzy' && (
        <div className="animate-slide-up">
          <div style={{
            background: 'rgba(139,92,246,0.1)', border: '1px solid rgba(139,92,246,0.2)',
            padding: '16px 20px', borderRadius: 'var(--radius-lg)', marginBottom: 24,
            display: 'flex', gap: 12, alignItems: 'center', color: '#c4b5fd', fontSize: 14
          }}>
            <GitMerge size={20} />
            <p>Leads flagged at ≥90% Levenshtein similarity on name + phone. Review each pair carefully before merging.</p>
          </div>

          {fuzzyLoading ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(340px, 1fr))', gap: 20 }}>
              {[1, 2, 3].map(i => <div key={i} className="skeleton" style={{ height: 200, borderRadius: 'var(--radius-lg)' }} />)}
            </div>
          ) : (fuzzyData ?? []).length === 0 ? (
            <div className="glass-card" style={{ padding: 60, textAlign: 'center' }}>
              <div style={{ width: 64, height: 64, background: 'var(--success-muted)', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 16px' }}>
                <CheckCircle size={32} color="var(--success)" />
              </div>
              <h3 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 8 }}>All clear!</h3>
              <p style={{ color: 'var(--text-muted)' }}>There are no pending fuzzy matches to review right now.</p>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(360px, 1fr))', gap: 20 }}>
              {(fuzzyData ?? []).map(pair => (
                <div key={pair.id} className="glass-card" style={{ padding: 24, position: 'relative', overflow: 'hidden' }}>
                  {/* Top glowing edge */}
                  <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 3, background: 'linear-gradient(90deg, #8b5cf6, #ec4899)' }} />
                  
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
                    <div style={{ background: 'rgba(139,92,246,0.15)', color: '#c4b5fd', padding: '4px 10px', borderRadius: 99, fontSize: 12, fontWeight: 700 }}>
                      {pair.match_score.toFixed(0)}% Match
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 24 }}>
                    <div style={{ flex: 1, background: 'var(--bg-input)', padding: 12, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 4 }}>Lead A</div>
                      <code style={{ fontSize: 12, color: 'var(--text-primary)' }}>{pair.lead_id_a.slice(0, 12)}…</code>
                    </div>
                    <div style={{ fontWeight: 800, color: 'var(--text-muted)', fontSize: 12 }}>VS</div>
                    <div style={{ flex: 1, background: 'var(--bg-input)', padding: 12, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 4 }}>Lead B</div>
                      <code style={{ fontSize: 12, color: 'var(--text-primary)' }}>{pair.lead_id_b.slice(0, 12)}…</code>
                    </div>
                  </div>

                  <div style={{ display: 'flex', gap: 12 }}>
                    <button
                      className="btn"
                      onClick={() => dismissMutation.mutate(pair.id)}
                      disabled={dismissMutation.isPending}
                      style={{ flex: 1, background: 'var(--bg-card)', border: '1px solid var(--border-strong)' }}
                    >
                      <X size={14} /> Dismiss
                    </button>
                    <button
                      className="btn btn-primary"
                      onClick={() => mergeMutation.mutate(pair.id)}
                      disabled={mergeMutation.isPending}
                      style={{ flex: 1, background: 'linear-gradient(135deg, #8b5cf6 0%, #ec4899 100%)' }}
                    >
                      <GitMerge size={14} /> Merge
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Enrichment Queue Tab */}
      {tab === 'enrichment' && (
        <div className="animate-slide-up">
          <div style={{
            background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.2)',
            padding: '16px 20px', borderRadius: 'var(--radius-lg)', marginBottom: 24,
            display: 'flex', gap: 12, alignItems: 'center', color: '#fcd34d', fontSize: 14
          }}>
            <Inbox size={20} />
            <p>Incomplete leads parked here. They will automatically un-park once enriched.</p>
          </div>

          {enrichLoading ? (
            <div className="skeleton" style={{ height: 300, borderRadius: 'var(--radius-lg)' }} />
          ) : (
            <div className="glass-card" style={{ overflow: 'hidden' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ background: 'var(--bg-card)', borderBottom: '1px solid var(--border)' }}>
                    <th style={{ padding: '16px 20px', textAlign: 'left', fontSize: 13, color: 'var(--text-muted)', fontWeight: 600, width: '30%' }}>Lead ID</th>
                    <th style={{ padding: '16px 20px', textAlign: 'left', fontSize: 13, color: 'var(--text-muted)', fontWeight: 600 }}>Missing Fields</th>
                  </tr>
                </thead>
                <tbody>
                  {(enrichmentData ?? []).length === 0 ? (
                    <tr>
                      <td colSpan={2} style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>
                        ✅ Enrichment queue is currently empty.
                      </td>
                    </tr>
                  ) : (
                    (enrichmentData ?? []).map(item => (
                      <tr key={item.id} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '16px 20px' }}>
                          <code style={{ fontSize: 13, color: 'var(--text-primary)', background: 'var(--bg-input)', padding: '4px 8px', borderRadius: 6 }}>
                            {item.lead_id.slice(0, 12)}…
                          </code>
                        </td>
                        <td style={{ padding: '16px 20px' }}>
                          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                            {item.missing_fields.map(f => (
                              <span key={f} style={{
                                background: 'rgba(245,158,11,0.15)', color: '#fbbf24',
                                border: '1px solid rgba(245,158,11,0.3)',
                                padding: '2px 8px', borderRadius: 99, fontSize: 12, fontWeight: 500
                              }}>
                                {f}
                              </span>
                            ))}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Pipeline Stats Tab */}
      {tab === 'stats' && stats && (
        <div className="animate-slide-up" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 24 }}>
          {(Object.keys(STAT_LABELS) as (keyof PipelineStats)[]).map(key => (
            <StatCard
              key={key}
              label={STAT_LABELS[key].label}
              value={(stats[key] ?? 0).toLocaleString()}
              gradient={STAT_LABELS[key].gradient}
              icon={STAT_LABELS[key].icon}
            />
          ))}
        </div>
      )}
    </div>
  );
}
