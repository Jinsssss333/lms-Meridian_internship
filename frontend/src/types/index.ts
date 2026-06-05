// All TypeScript types matching the backend schemas exactly

export type LeadStatus = 'Active' | 'Archived' | 'Blacklisted' | 'Terminated' | 'Recycling';
export type LeadType = 'paid' | 'self_sourced';
export type LeadScoreTier = 'hot' | 'warm' | 'cold';
export type ContactPreference = 'call' | 'whatsapp' | 'email' | 'sms';
export type UserRole = 'Sales Head' | 'TL' | 'Sales Executive' | 'Admin' | 'Manager';
export type CRMSyncStatus = 'pending' | 'synced' | 'failed' | 'skipped';
export type PipelineStatus = 'raw' | 'cleaning' | 'enrichment_needed' | 'fuzzy_flagged' | 'ready' | 'assigned' | 'rejected';
export type PipelineStage = 'New' | 'Contacted' | 'Interested' | 'Negotiating' | 'Closed Won' | 'Closed Lost';

export interface User {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone?: string;
  role: UserRole;
  is_active: boolean;
  team_id?: string;
  is_eligible_for_routing: boolean;
  max_active_leads_cap: number;
  current_active_leads: number;
  weighted_share: number;
  created_at: string;
  updated_at: string;
}

export interface Team {
  id: string;
  name: string;
  description?: string;
  tl_id?: string;
  is_active: boolean;
  team_size: number;
  team_conversion_rate: number;
  member_count?: number;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  first_name: string;
  last_name?: string;
  email?: string;
  phone?: string;
  deal_size?: number;
  lead_source?: string;
  lead_type: LeadType;
  status: LeadStatus;
  processing_status: PipelineStatus;
  pipeline_stage?: PipelineStage;
  lead_score: number;
  lead_score_tier?: LeadScoreTier;
  score_breakdown?: Record<string, number>;
  contact_preference?: ContactPreference;
  preferred_contact_window?: string;
  consent_timestamp?: string;
  consent_channel?: string;
  crm_sync_status: CRMSyncStatus;
  assigned_agent_id?: string;
  primary_owner_id?: string;
  secondary_collaborator_id?: string;
  assigned_tl_id?: string;
  age_clock?: string;
  sla_clock?: string;
  sla_breached: boolean;
  age_breached: boolean;
  paid_lead_flagged: boolean;
  contact_lock_status: boolean;
  contact_lock_expires_at?: string;
  opted_out: boolean;
  dnd_registered: boolean;
  grace_extension_count: number;
  utm_source?: string;
  utm_campaign?: string;
  tags?: string[];
  first_touch_source?: string;
  last_touch_source?: string;
  created_at: string;
  updated_at: string;
}

export interface LeadActivityLog {
  id: string;
  lead_id: string;
  activity_type: string;
  performed_by_id?: string;
  description?: string;
  activity_metadata?: Record<string, unknown>;
  is_meaningful_contact: boolean;
  created_at: string;
}

export interface FuzzyMatchReview {
  id: string;
  lead_id_a: string;
  lead_id_b: string;
  match_score: number;
  reviewed: boolean;
  review_action?: string;
  created_at: string;
}

export interface DashboardStats {
  total_leads: number;
  new_today: number;
  active_leads: number;
  sla_breached_count: number;
  age_breached_count: number;
  hot_leads: number;
  warm_leads: number;
  cold_leads: number;
  conversion_rate: number;
  avg_lead_score: number;
  paid_lead_flagged_count: number;
}

export interface SourcePerformance {
  source: string;
  total_leads: number;
  contacted_pct: number;
  converted_pct: number;
  avg_lead_score: number;
}

export interface StageMetrics {
  stage: string;
  lead_count: number;
  avg_time_in_stage_hours: number;
  sla_breach_count: number;
}

export interface FunnelData {
  stages: StageMetrics[];
}

export interface SLABreachReport {
  lead_id: string;
  lead_name: string;
  stage: string;
  agent_name?: string;
  breached_at?: string;
  hours_overdue: number;
}

export interface AgingReport {
  lead_id: string;
  lead_name: string;
  days_since_contact: number;
  stage: string;
  agent_name?: string;
}

export interface AgentPerformance {
  agent_id: string;
  agent_name: string;
  total_leads: number;
  active_leads: number;
  converted: number;
  conversion_rate: number;
  avg_response_time_hours: number;
}

export interface PaginatedResponse<T> {
  total: number;
  page: number;
  page_size: number;
  items: T[];
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user_role: UserRole;
  team_id?: string;
}

export interface OTPPendingResponse {
  detail: string;
  otp_sent_to: string;  // masked email e.g. "jo***@company.com"
}

export interface SLAPolicy {
  id: string;
  stage: string;
  lead_type?: string;
  max_hours: number;
  escalation_agent_hours?: number;
  escalation_tl_hours?: number;
  escalation_head_hours?: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// ---- New types from MeriBoy Agent Spec ----

export type ContactLeadType = 'self_sourced' | 'assigned' | 'imported';

export interface LeadSource {
  id: string;
  name: string;
  default_followup_channel?: string;
  daily_intake_cap?: number;
  weekly_intake_cap?: number;
  is_active: boolean;
  created_at: string;
}

export interface LeadFor {
  id: string;
  name: string;
  is_active: boolean;
  created_at: string;
}

export interface Contact {
  id: string;
  lead_source_id?: string;
  lead_for_id?: string;
  lead_priority: 'High' | 'Medium' | 'Low';
  lead_type: ContactLeadType;
  contact_person: string;
  company_name?: string;
  mobile: string;
  whatsapp?: string;
  email?: string;
  address?: string;
  country?: string;
  state?: string;
  city?: string;
  pincode?: string;
  reference_person?: string;
  reference_mobile?: string;
  lead_status: string;
  allocated_to_id?: string;
  added_by_id?: string;
  opted_out: boolean;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

export interface FollowUp {
  id: string;
  contact_id: string;
  reporting_details: string;
  status: string;
  lead_status: string;
  next_followup_date?: string;
  next_followup_time?: string;
  is_overdue: boolean;
  performed_by_id: string;
  created_at: string;
}

export interface TaskCategory {
  id: string;
  name: string;
  is_active: boolean;
}

export interface TaskLabel {
  id: string;
  name: string;
  color: string;
  is_active: boolean;
}

export interface ContactTask {
  id: string;
  title: string;
  category_id?: string;
  contact_id?: string;
  start_date: string;
  due_date?: string;
  without_due_date: boolean;
  assigned_to_id: string;
  label_id?: string;
  description?: string;
  status: 'Incomplete' | 'Complete' | 'Overdue';
  created_at: string;
  updated_at: string;
}

export interface EmailTemplate {
  id: string;
  title: string;
  subject: string;
  body_html: string;
  is_active: boolean;
  created_at: string;
}

export interface WhatsAppTemplate {
  id: string;
  category: string;
  title: string;
  message: string;
  is_active: boolean;
  created_at: string;
}

export interface RolePermission {
  role: string;
  module: string;
  can_view: boolean;
  can_add: boolean;
  can_edit: boolean;
  can_delete: boolean;
}

export interface MenuAssignment {
  role: string;
  menu_key: string;
  is_visible: boolean;
  sort_order: number;
}

export interface AgentPerformanceScore {
  id: string;
  agent_id: string;
  week_start: string;
  contact_rate: number;
  conversion_rate: number;
  avg_time_to_first_contact_mins: number;
  sla_breach_count: number;
  followup_compliance_pct: number;
  composite_score: number;
  routing_weight: number;
}

export interface LeaveCalendar {
  id: string;
  agent_id: string;
  leave_start: string;
  leave_end: string;
  approved_by_id?: string;
  is_approved: boolean;
  is_retroactive: boolean;
  created_at: string;
}
