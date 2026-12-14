export type IncidentStatus =
  | 'PENDING'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'RESOLVED'
  | 'CANCELLED'

export type IncidentType =
  | 'MEDICAL'
  | 'FIRE'
  | 'ACCIDENT'
  | 'NATURAL_DISASTER'
  | 'OTHER'

export type IncidentSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'

export type UserRole = 'CITIZEN' | 'VOLUNTEER' | 'ADMIN'

export type AssignmentStatus =
  | 'ASSIGNED'
  | 'ACCEPTED'
  | 'DECLINED'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'CANCELLED'

export interface AdminPagedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface AdminAuditLogItem {
  id: string
  admin_id: string | null
  admin_name?: string | null
  action: string
  target_type: string
  target_id: string
  details?: Record<string, unknown> | string | null
  reason?: string | null
  created_at: string
}

export interface AdminIncidentListItem {
  id: string
  tracking_number?: string
  title: string | null
  description?: string | null
  incident_type?: IncidentType | string | null
  type?: IncidentType | string
  severity: IncidentSeverity | string
  status: IncidentStatus | string
  is_sos: boolean
  address: string | null
  latitude: number
  longitude: number
  reporter_id: string | null
  reporter_name: string | null
  reporter_phone_masked?: string | null
  operational_priority: IncidentSeverity | string
  ai_suggested_severity?: IncidentSeverity | string | null
  ai_severity_confidence?: number | null
  ai_severity_reasoning?: string | null
  ai_severity_factors?: {
    critical_safeguards_triggered?: string[]
    negations_detected?: string[]
    text_factors?: string[]
    multimodal_cues?: string[]
    raw_score?: number
    [key: string]: unknown
  } | null
  ai_severity_status?: string | null
  is_severity_discrepancy: boolean
  assigned_volunteers_count: number
  assigned_volunteer_names?: string[]
  estimated_volunteers_needed?: number | null
  dispatched_volunteers_count?: number | null
  volunteer_matching_status?: string | null
  volunteer_matching_metadata?: {
    status?: string
    target_count?: number
    matched_count?: number
    search_radius_km?: number
    fallback_extended_radius_used?: boolean
    uncontacted_pool_count?: number
    freshness_cutoff?: string
    notes?: string
    demand_breakdown?: {
      base?: number
      category_mod?: number
      risk_mod?: number
      clamped_pre?: number
      final?: number
      factors_applied?: string[]
      breakdown?: string
    }
    candidates?: Array<{
      volunteer_id: string
      user_id: string
      distance_km: number
      active_assignments_count: number
      is_available: boolean
    }>
    [key: string]: unknown
  } | null
  created_at: string
  updated_at: string
}

export interface AdminVolunteerCandidateSummary {
  volunteer_id: string
  user_id: string
  distance_km: number
  active_assignments_count: number
  is_available: boolean
}

export interface AdminVolunteerRedispatchRequest {
  additional_volunteers_needed: number
  search_radius_km?: number
  reason: string
  notes?: string
}

export interface AdminVolunteerRedispatchResponse {
  incident_id: string
  previous_dispatched_count: number
  new_dispatched_count: number
  total_dispatched_count: number
  status: string
  candidates: AdminVolunteerCandidateSummary[]
  metadata: Record<string, unknown>
}

export interface AdminIncidentPriorityOverride {
  operational_priority: IncidentSeverity
  reason: string
}

export interface AdminAssignmentItem {
  id: string
  volunteer_id: string
  volunteer_name: string
  volunteer_phone: string | null
  status: AssignmentStatus | string
  assigned_at: string
  responded_at: string | null
  completed_at: string | null
  notes: string | null
}

export interface AdminIncidentDetail extends AdminIncidentListItem {
  reporter_phone: string | null
  reporter_email?: string | null
  assignments: AdminAssignmentItem[]
  audit_logs: AdminAuditLogItem[]
}

export interface EmergencyContactItem {
  id: string
  name: string
  phone_number: string
  relationship?: string | null
}

export interface AdminUserListItem {
  id: string
  full_name: string
  phone_number?: string
  phone_number_masked?: string
  email: string | null
  role: UserRole | string
  is_active: boolean
  emergency_contacts_count: number
  reported_incidents_count: number
  created_at: string
  updated_at: string
}

export interface AdminUserDetail extends AdminUserListItem {
  phone_number: string
  emergency_contacts: EmergencyContactItem[]
  audit_logs: AdminAuditLogItem[]
}

export interface AdminVolunteerListItem {
  id: string
  user_id: string
  full_name: string
  phone_number?: string
  phone_number_masked?: string
  email: string | null
  is_available: boolean
  is_user_active: boolean
  current_latitude: number | null
  current_longitude: number | null
  active_assignments_count: number
  completed_assignments_count?: number
  total_assignments_count?: number
  created_at: string
}

export interface AdminVolunteerDetail extends AdminVolunteerListItem {
  phone_number: string
  assignments: AdminAssignmentItem[]
  recent_assignments?: AdminAssignmentItem[]
  audit_logs: AdminAuditLogItem[]
}

export interface AdminStatsOverview {
  total_incidents: number
  active_emergencies: number
  pending_incidents: number
  in_progress_incidents: number
  resolved_incidents: number
  sos_alerts_count: number
  total_volunteers: number
  available_volunteers: number
  total_citizens: number
  generated_at: string
}

export interface DistributionItem {
  category: string
  count: number
}

export interface DailyTrendPoint {
  date: string
  total: number
  resolved: number
  sos: number
  regular: number
  day_label: string
}

export interface AdminIncidentStats {
  type_distribution: Record<string, number> | DistributionItem[]
  severity_distribution: Record<string, number> | DistributionItem[]
  status_distribution?: Record<string, number>
  daily_trends: DailyTrendPoint[]
  avg_assignment_time_seconds: number | null
  avg_resolution_time_seconds: number | null
  period_label?: string
  month?: number | null
  year?: number | null
  total_incidents_period?: number
  total_sos_period?: number
}

export interface CurrentAdminUser {
  id: string
  full_name: string
  phone_number: string
  email: string | null
  role: UserRole
  is_active: boolean
}

export function getIncidentTrackingId(inc: { id: string; tracking_number?: string }): string {
  if (inc.tracking_number) return inc.tracking_number
  return `INC-${inc.id.slice(0, 8).toUpperCase()}`
}

export function getIncidentCategory(inc: { incident_type?: string | null; type?: string }): string {
  return inc.incident_type || inc.type || 'EMERGENCY'
}
