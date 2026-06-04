import { apiClient } from './client'
import type {
  Lead,
  PaginatedResponse,
  LeadActivityLog,
} from '../types'

export type LeadFilters = {
  page?: number;
  page_size?: number;
  status?: string;
  stage?: string;
  lead_type?: string;
  score_tier?: string;
  sla_breached?: boolean;
  assigned_agent_id?: string;
  search?: string;
}

export const leadsApi = {
  /** Get paginated list of leads */
  getLeads: async (filters: LeadFilters = {}): Promise<PaginatedResponse<Lead>> => {
    const params = Object.fromEntries(
      Object.entries(filters).filter(([, v]) => v !== undefined && v !== '' && v !== null)
    )
    const { data } = await apiClient.get<PaginatedResponse<Lead>>('/leads', { params })
    return data
  },

  /** Get a single lead by ID */
  getLead: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.get<Lead>(`/leads/${id}`)
    return data
  },

  /** Create a new lead */
  createLead: async (payload: Record<string, unknown>): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>('/leads', payload)
    return data
  },

  /** Update lead fields */
  updateLead: async (id: string, payload: Record<string, unknown>): Promise<Lead> => {
    const { data } = await apiClient.patch<Lead>(`/leads/${id}`, payload)
    return data
  },

  /** Delete a lead */
  deleteLead: async (id: string): Promise<void> => {
    await apiClient.delete(`/leads/${id}`)
  },

  /** Assign lead to an agent */
  assignLead: async (id: string, agentId: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/assign`, { agent_id: agentId })
    return data
  },

  /** Unassign lead */
  unassignLead: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/unassign`)
    return data
  },

  /** Change lead stage */
  changeStage: async (id: string, stage: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/stage`, { stage })
    return data
  },

  /** Opt-out lead */
  optOut: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/opt-out`)
    return data
  },

  /** Lock lead (claim for editing) */
  lockLead: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/lock`)
    return data
  },

  /** Unlock lead */
  unlockLead: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/unlock`)
    return data
  },

  /** Blacklist lead */
  blacklistLead: async (id: string, reason: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/blacklist`, { reason })
    return data
  },

  /** Archive lead */
  archiveLead: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/archive`)
    return data
  },

  /** Recycle lead */
  recycleLead: async (id: string): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${id}/recycle`)
    return data
  },

  /** Get activity log for a lead */
  getActivity: async (leadId: string): Promise<LeadActivityLog[]> => {
    const { data } = await apiClient.get<LeadActivityLog[]>(`/leads/${leadId}/activity`)
    return data
  },

  /** Get activities (alias) */
  getActivities: async (leadId: string): Promise<LeadActivityLog[]> => {
    const { data } = await apiClient.get<LeadActivityLog[]>(`/leads/${leadId}/activity`)
    return data
  },

  /** Log activity on a lead */
  logActivity: async (
    leadId: string,
    activityType: string,
    description?: string,
    isMeaningfulContact?: boolean,
  ): Promise<LeadActivityLog> => {
    const { data } = await apiClient.post<LeadActivityLog>(`/leads/${leadId}/activity`, {
      activity_type: activityType,
      description,
      is_meaningful_contact: isMeaningfulContact ?? false,
    })
    return data
  },

  /** Bulk assign leads */
  bulkAssign: async (leadIds: string[], agentId: string): Promise<{ updated: number }> => {
    const { data } = await apiClient.post<{ updated: number }>('/leads/bulk/assign', {
      lead_ids: leadIds,
      agent_id: agentId,
    })
    return data
  },

  /** Bulk archive leads */
  bulkArchive: async (leadIds: string[]): Promise<{ updated: number }> => {
    const { data } = await apiClient.post<{ updated: number }>('/leads/bulk/archive', {
      lead_ids: leadIds,
    })
    return data
  },

  /** Add collaborator to lead */
  addCollaborator: async (
    leadId: string,
    userId: string,
    commissionShare: number
  ): Promise<Lead> => {
    const { data } = await apiClient.post<Lead>(`/leads/${leadId}/collaborators`, {
      user_id: userId,
      commission_share: commissionShare,
    })
    return data
  },

  /** Remove collaborator */
  removeCollaborator: async (leadId: string, userId: string): Promise<Lead> => {
    const { data } = await apiClient.delete<Lead>(`/leads/${leadId}/collaborators/${userId}`)
    return data
  },

  /** Get fuzzy match pairs */
  getFuzzyMatches: async (): Promise<unknown[]> => {
    const { data } = await apiClient.get('/pipeline/fuzzy-matches')
    return data
  },

  /** Merge fuzzy match */
  mergeFuzzyMatch: async (matchId: string, keepLeadId: string): Promise<void> => {
    await apiClient.post(`/pipeline/fuzzy-matches/${matchId}/merge`, {
      keep_lead_id: keepLeadId,
    })
  },

  /** Dismiss fuzzy match */
  dismissFuzzyMatch: async (matchId: string): Promise<void> => {
    await apiClient.post(`/pipeline/fuzzy-matches/${matchId}/dismiss`)
  },

  /** Export leads to CSV */
  exportLeads: async (filters: LeadFilters = {}): Promise<Blob> => {
    const params = Object.fromEntries(
      Object.entries(filters).filter(([, v]) => v !== undefined && v !== '')
    )
    const { data } = await apiClient.get('/leads/export', {
      params,
      responseType: 'blob',
    })
    return data
  },

  /** Override lead score */
  scoreOverride: async (id: string, newScore: number, reason: string): Promise<Lead> => {
    const { data } = await apiClient.post<any>(`/leads/${id}/score-override`, {
      new_score: newScore,
      reason,
    })
    return data.lead
  },

  /** Rollback lead stage */
  rollbackStage: async (id: string, stage: string, reason: string): Promise<Lead> => {
    const { data } = await apiClient.post<any>(`/leads/${id}/rollback-stage`, {
      stage,
      reason,
    })
    return data.lead
  },
}
