import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { leadsApi, type LeadFilters } from '../api/leads';
import toast from 'react-hot-toast';
import type { Lead, LeadActivityLog } from '../types';

export type { LeadFilters };

export const LEADS_QUERY_KEY = 'leads';
export const LEAD_QUERY_KEY = 'lead';

export function useLeads(filters: LeadFilters = {}) {
  return useQuery({
    queryKey: [LEADS_QUERY_KEY, filters],
    queryFn: () => leadsApi.getLeads(filters),
    placeholderData: (prev) => prev,
    staleTime: 30_000,
  });
}

export function useLead(id: string) {
  return useQuery({
    queryKey: [LEAD_QUERY_KEY, id],
    queryFn: () => leadsApi.getLead(id),
    enabled: !!id,
  });
}

export function useLeadActivity(leadId: string) {
  return useQuery<LeadActivityLog[]>({
    queryKey: ['lead-activity', leadId],
    queryFn: () => leadsApi.getActivity(leadId),
    enabled: !!leadId,
    refetchInterval: 30_000,
  });
}

// Alias kept for compatibility
export const useLeadActivities = useLeadActivity;

export function useAssignLead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ leadId, agentId }: { leadId: string; agentId: string }) =>
      leadsApi.assignLead(leadId, agentId),
    onSuccess: (_data, { leadId }) => {
      qc.invalidateQueries({ queryKey: [LEAD_QUERY_KEY, leadId] });
      qc.invalidateQueries({ queryKey: [LEADS_QUERY_KEY] });
      toast.success('Lead assigned');
    },
    onError: () => toast.error('Failed to assign lead'),
  });
}

export function useChangeStage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ leadId, stage }: { leadId: string; stage: string }) =>
      leadsApi.changeStage(leadId, stage),
    onSuccess: (_data, { leadId }) => {
      qc.invalidateQueries({ queryKey: [LEAD_QUERY_KEY, leadId] });
      qc.invalidateQueries({ queryKey: [LEADS_QUERY_KEY] });
      toast.success('Stage updated');
    },
    onError: () => toast.error('Failed to change stage'),
  });
}

export function useLogActivity() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      leadId,
      activityType,
      description,
      isMeaningfulContact,
    }: {
      leadId: string;
      activityType: string;
      description?: string;
      isMeaningfulContact?: boolean;
    }) => leadsApi.logActivity(leadId, activityType, description, isMeaningfulContact),
    onSuccess: (_data, { leadId }) => {
      qc.invalidateQueries({ queryKey: ['lead-activity', leadId] });
      qc.invalidateQueries({ queryKey: [LEAD_QUERY_KEY, leadId] });
    },
  });
}

// Legacy alias
export const useAddActivity = useLogActivity;

export function useOptOut() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => leadsApi.optOut(id),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: [LEADS_QUERY_KEY] });
      qc.setQueryData([LEAD_QUERY_KEY, data.id], data);
      toast.success('Lead opted out');
    },
    onError: () => toast.error('Failed to opt out lead'),
  });
}

export function useArchiveLead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => leadsApi.archiveLead(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: [LEADS_QUERY_KEY] });
      toast.success('Lead archived');
    },
    onError: () => toast.error('Failed to archive lead'),
  });
}

export function useBlacklistLead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      leadsApi.blacklistLead(id, reason),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: [LEADS_QUERY_KEY] });
      toast.success('Lead blacklisted');
    },
    onError: () => toast.error('Failed to blacklist lead'),
  });
}

export function useBulkAssign() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ leadIds, agentId }: { leadIds: string[]; agentId: string }) =>
      leadsApi.bulkAssign(leadIds, agentId),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: [LEADS_QUERY_KEY] });
      toast.success(`${data.updated} leads assigned`);
    },
    onError: () => toast.error('Bulk assign failed'),
  });
}

export function useScoreOverride() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ leadId, newScore, reason }: { leadId: string; newScore: number; reason: string }) =>
      leadsApi.scoreOverride(leadId, newScore, reason),
    onSuccess: (_data, { leadId }) => {
      qc.invalidateQueries({ queryKey: [LEAD_QUERY_KEY, leadId] });
      qc.invalidateQueries({ queryKey: ['lead-activity', leadId] });
    },
  });
}

export function useRollbackStage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ leadId, stage, reason }: { leadId: string; stage: string; reason: string }) =>
      leadsApi.rollbackStage(leadId, stage, reason),
    onSuccess: (_data, { leadId }) => {
      qc.invalidateQueries({ queryKey: [LEAD_QUERY_KEY, leadId] });
      qc.invalidateQueries({ queryKey: ['lead-activity', leadId] });
    },
  });
}
