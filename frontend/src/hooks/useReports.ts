import { useQuery } from '@tanstack/react-query'
import { reportsApi } from '../api/reports'

export function useDashboardStats() {
  return useQuery({
    queryKey: ['dashboard-stats'],
    queryFn:  reportsApi.getDashboardStats,
    refetchInterval: 60000, // refresh every minute
    staleTime: 30000,
  })
}

export function useSourcePerformance() {
  return useQuery({
    queryKey: ['source-performance'],
    queryFn:  reportsApi.getSourcePerformance,
    staleTime: 120000,
  })
}

export function usePipelineFunnel() {
  return useQuery({
    queryKey: ['pipeline-funnel'],
    queryFn:  reportsApi.getPipelineFunnel,
    staleTime: 60000,
  })
}

export function useSLABreachReport(limit = 50) {
  return useQuery({
    queryKey: ['sla-breach', limit],
    queryFn:  () => reportsApi.getSLABreachReport(limit),
    refetchInterval: 30000,
  })
}

export function useAgingReport(thresholdDays = 3) {
  return useQuery({
    queryKey: ['aging-report', thresholdDays],
    queryFn:  () => reportsApi.getAgingReport(thresholdDays),
    staleTime: 60000,
  })
}

export function useAgentPerformance() {
  return useQuery({
    queryKey: ['agent-performance'],
    queryFn:  reportsApi.getAgentPerformance,
    staleTime: 120000,
  })
}
