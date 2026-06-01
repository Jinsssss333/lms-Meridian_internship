import { apiClient } from './client'
import type {
  DashboardStats,
  SourcePerformance,
  FunnelData,
  SLABreachReport,
  AgingReport,
  AgentPerformance,
} from '../types'

export const reportsApi = {
  /** Get overall dashboard statistics */
  getDashboardStats: async (): Promise<DashboardStats> => {
    const { data } = await apiClient.get<DashboardStats>('/reports/dashboard')
    return data
  },

  /** Get source performance breakdown */
  getSourcePerformance: async (): Promise<SourcePerformance[]> => {
    const { data } = await apiClient.get<SourcePerformance[]>('/reports/source-performance')
    return data
  },

  /** Get pipeline stage funnel data */
  getPipelineFunnel: async (): Promise<FunnelData> => {
    const { data } = await apiClient.get<FunnelData>('/reports/pipeline-funnel')
    return data
  },

  /** Get SLA breach report */
  getSLABreachReport: async (limit = 50): Promise<SLABreachReport[]> => {
    const { data } = await apiClient.get<SLABreachReport[]>('/reports/sla-breach', {
      params: { limit },
    })
    return data
  },

  /** Get aging report (leads not contacted in X days) */
  getAgingReport: async (threshold_days = 3): Promise<AgingReport[]> => {
    const { data } = await apiClient.get<AgingReport[]>('/reports/aging', {
      params: { threshold_days },
    })
    return data
  },

  /** Get agent performance report */
  getAgentPerformance: async (): Promise<AgentPerformance[]> => {
    const { data } = await apiClient.get<AgentPerformance[]>('/reports/agent-performance')
    return data
  },

  /** Export source performance as CSV */
  exportSourcePerformance: async (): Promise<Blob> => {
    const { data } = await apiClient.get('/reports/source-performance/export', {
      responseType: 'blob',
    })
    return data
  },

  /** Export SLA breach report as CSV */
  exportSLABreachReport: async (): Promise<Blob> => {
    const { data } = await apiClient.get('/reports/sla-breach/export', {
      responseType: 'blob',
    })
    return data
  },

  /** Export aging report as CSV */
  exportAgingReport: async (threshold_days = 3): Promise<Blob> => {
    const { data } = await apiClient.get('/reports/aging/export', {
      params: { threshold_days },
      responseType: 'blob',
    })
    return data
  },

  /** Export agent performance as CSV */
  exportAgentPerformance: async (): Promise<Blob> => {
    const { data } = await apiClient.get('/reports/agent-performance/export', {
      responseType: 'blob',
    })
    return data
  },
}

/** Utility: trigger browser download of a blob */
export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a   = document.createElement('a')
  a.href     = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}
