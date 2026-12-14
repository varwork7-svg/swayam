import React, { useState } from 'react'
import {
  AlertTriangle,
  MapPin,
  Phone,
  Radio,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  User,
  UserPlus,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Modal } from '../components/Modal'
import { StatusBadge } from '../components/StatusBadge'
import { apiService } from '../services/api'
import {
  type AdminIncidentDetail,
  getIncidentCategory,
  getIncidentTrackingId,
  type IncidentSeverity,
  type IncidentStatus,
} from '../types/admin'

interface IncidentDetailModalProps {
  incidentId: string | null
  onClose: () => void
  onSuccessToast?: (msg: string) => void
  onErrorToast?: (msg: string) => void
}

export const IncidentDetailModal: React.FC<IncidentDetailModalProps> = ({
  incidentId,
  onClose,
  onSuccessToast,
  onErrorToast,
}) => {
  const queryClient = useQueryClient()
  const [activeTab, setActiveTab] = useState<'info' | 'dispatch' | 'redispatch' | 'priority' | 'status' | 'audit'>('info')

  // Form states
  const [selectedVolunteerId, setSelectedVolunteerId] = useState('')
  const [dispatchNotes, setDispatchNotes] = useState('')
  const [dispatchReason, setDispatchReason] = useState('')

  // Re-dispatch form states
  const [redispatchCount, setRedispatchCount] = useState<number>(2)
  const [redispatchRadius, setRedispatchRadius] = useState<number>(15)
  const [redispatchReason, setRedispatchReason] = useState('')
  const [redispatchNotes, setRedispatchNotes] = useState('')

  const [newPriority, setNewPriority] = useState<IncidentSeverity>('MEDIUM')
  const [priorityReason, setPriorityReason] = useState('')

  const [newStatus, setNewStatus] = useState<IncidentStatus>('IN_PROGRESS')
  const [statusReason, setStatusReason] = useState('')

  // Query incident detail
  const { data: incident, isLoading, error } = useQuery<AdminIncidentDetail>({
    queryKey: ['admin_incident_detail', incidentId],
    queryFn: async () => {
      const data = await apiService.getIncidentDetail(incidentId!)
      if (data?.operational_priority) {
        setNewPriority(data.operational_priority as IncidentSeverity)
      }
      return data
    },
    enabled: !!incidentId,
  })

  // Query available volunteers for dispatch
  const { data: volunteersData } = useQuery({
    queryKey: ['admin_volunteers_available'],
    queryFn: () => apiService.getVolunteers({ is_available: true, page_size: 50 }),
    enabled: activeTab === 'dispatch',
  })

  // Priority Mutation
  const priorityMutation = useMutation({
    mutationFn: () =>
      apiService.overrideIncidentPriority(incidentId!, {
        operational_priority: newPriority,
        reason: priorityReason,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin_incidents'] })
      queryClient.invalidateQueries({ queryKey: ['admin_incident_detail', incidentId] })
      queryClient.invalidateQueries({ queryKey: ['admin_overview_stats'] })
      setPriorityReason('')
      setActiveTab('info')
      onSuccessToast?.(`Operational priority updated to ${newPriority}.`)
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to update operational priority'
      onErrorToast?.(msg)
    },
  })

  // Dispatch Mutation
  const dispatchMutation = useMutation({
    mutationFn: () =>
      apiService.assignVolunteer(incidentId!, {
        volunteer_id: selectedVolunteerId,
        notes: dispatchNotes || undefined,
        reason: dispatchReason || 'Dispatched by command center admin',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin_incidents'] })
      queryClient.invalidateQueries({ queryKey: ['admin_incident_detail', incidentId] })
      queryClient.invalidateQueries({ queryKey: ['admin_overview_stats'] })
      queryClient.invalidateQueries({ queryKey: ['admin_volunteers'] })
      setSelectedVolunteerId('')
      setDispatchNotes('')
      setDispatchReason('')
      setActiveTab('info')
      onSuccessToast?.('Volunteer responder dispatched successfully.')
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to dispatch volunteer'
      onErrorToast?.(msg)
    },
  })

  // Re-dispatch Mutation
  const redispatchMutation = useMutation({
    mutationFn: () =>
      apiService.redispatchVolunteers(incidentId!, {
        additional_volunteers_needed: redispatchCount,
        search_radius_km: redispatchRadius || undefined,
        reason: redispatchReason,
        notes: redispatchNotes || undefined,
      }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['admin_incidents'] })
      queryClient.invalidateQueries({ queryKey: ['admin_incident_detail', incidentId] })
      queryClient.invalidateQueries({ queryKey: ['admin_overview_stats'] })
      setRedispatchReason('')
      setRedispatchNotes('')
      setActiveTab('info')
      onSuccessToast?.(
        `Re-dispatch complete: ${data.new_dispatched_count} additional volunteer(s) alerted. Total dispatched: ${data.total_dispatched_count}.`
      )
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to re-dispatch volunteers'
      onErrorToast?.(msg)
    },
  })

  // Status Mutation
  const statusMutation = useMutation({
    mutationFn: () =>
      apiService.updateIncidentStatus(incidentId!, {
        status: newStatus,
        reason: statusReason || 'Status updated via admin command center',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin_incidents'] })
      queryClient.invalidateQueries({ queryKey: ['admin_incident_detail', incidentId] })
      queryClient.invalidateQueries({ queryKey: ['admin_overview_stats'] })
      setStatusReason('')
      setActiveTab('info')
      onSuccessToast?.(`Incident status updated to ${newStatus}.`)
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to update status'
      onErrorToast?.(msg)
    },
  })

  if (!incidentId) return null

  return (
    <Modal
      isOpen={!!incidentId}
      onClose={onClose}
      title={incident ? `Incident #${getIncidentTrackingId(incident)}` : 'Loading Incident...'}
      maxWidth="780px"
    >
      {isLoading && (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
          Retrieving telemetry and responders...
        </div>
      )}

      {error && (
        <div style={{ padding: '1rem', background: '#fee2e2', color: '#b91c1c', borderRadius: 'var(--radius-md)' }}>
          Error loading incident telemetry.
        </div>
      )}

      {incident && (
        <div>
          {/* Subheader Title & Badges */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '0.75rem',
              marginBottom: '1.25rem',
            }}
          >
            <div>
              <h3 style={{ fontSize: '1.2rem', fontWeight: 700, color: 'var(--text-main)' }}>
                {incident.title || 'Emergency Call'}
              </h3>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>
                Reported {new Date(incident.created_at).toLocaleString()}
              </span>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <span className="badge badge-assigned">{getIncidentCategory(incident)}</span>
              <span
                className="badge"
                title="Operational Priority"
                style={{
                  background:
                    incident.operational_priority === 'CRITICAL'
                      ? '#fee2e2'
                      : incident.operational_priority === 'HIGH'
                      ? '#ffedd5'
                      : '#e0f2fe',
                  color:
                    incident.operational_priority === 'CRITICAL'
                      ? '#b91c1c'
                      : incident.operational_priority === 'HIGH'
                      ? '#c2410c'
                      : '#0369a1',
                  border: '1px solid var(--border-subtle)',
                  fontWeight: 700,
                }}
              >
                Priority: {incident.operational_priority || incident.severity}
              </span>
              <span
                className="badge"
                title="Citizen Reported Severity"
                style={{
                  background: '#f1f5f9',
                  color: 'var(--text-muted)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                Citizen: {incident.severity}
              </span>
              <StatusBadge status={incident.status} isSos={incident.is_sos} />
            </div>
          </div>

          {/* Navigation Tabs */}
          <div
            style={{
              display: 'flex',
              borderBottom: '1px solid var(--border-subtle)',
              marginBottom: '1.5rem',
              gap: '0.5rem',
              overflowX: 'auto',
            }}
          >
            {(['info', 'dispatch', 'redispatch', 'priority', 'status', 'audit'] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                id={`modal-tab-${tab}`}
                style={{
                  padding: '0.5rem 1rem',
                  background: 'transparent',
                  border: 'none',
                  borderBottom: activeTab === tab ? '2px solid var(--primary)' : '2px solid transparent',
                  color: activeTab === tab ? 'var(--text-main)' : 'var(--text-muted)',
                  fontWeight: activeTab === tab ? 600 : 500,
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                  textTransform: 'capitalize',
                  whiteSpace: 'nowrap',
                }}
              >
                {tab === 'info'
                  ? 'Details & Responders'
                  : tab === 'dispatch'
                  ? 'Manual Dispatch'
                  : tab === 'redispatch'
                  ? 'Re-dispatch Nearest'
                  : tab === 'priority'
                  ? 'Override Priority'
                  : tab === 'status'
                  ? 'Override Status'
                  : 'Audit Trail'}
              </button>
            ))}
          </div>

          {/* TAB: INFO */}
          {activeTab === 'info' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {/* Location & Details Card */}
              <div
                style={{
                  padding: '1rem',
                  background: '#f8fafc',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.6rem', marginBottom: '0.6rem' }}>
                  <MapPin size={16} color="var(--primary)" style={{ marginTop: '2px', flexShrink: 0 }} />
                  <div>
                    <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)' }}>
                      {incident.address || 'GPS Coordinates Provided'}
                    </span>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'monospace' }}>
                      Lat: {incident.latitude.toFixed(6)}, Lng: {incident.longitude.toFixed(6)}
                    </div>
                  </div>
                </div>

                {incident.description && (
                  <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '0.5rem', lineHeight: 1.4 }}>
                    {incident.description}
                  </p>
                )}

                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '1.5rem',
                    marginTop: '0.75rem',
                    paddingTop: '0.75rem',
                    borderTop: '1px solid var(--border-subtle)',
                    fontSize: '0.8rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: 'var(--text-muted)' }}>
                    <User size={14} color="var(--text-dim)" />
                    <span>Reporter: <strong style={{ color: 'var(--text-main)' }}>{incident.reporter_name || 'Anonymous'}</strong></span>
                  </div>
                  {incident.reporter_phone && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: 'var(--text-muted)' }}>
                      <Phone size={14} color="var(--accent-emerald)" />
                      <span>Contact: <strong style={{ color: 'var(--text-main)' }}>{incident.reporter_phone}</strong></span>
                    </div>
                  )}
                </div>
              </div>

              {/* AI Severity Triage Telemetry Card */}
              <div
                style={{
                  padding: '1.25rem',
                  background: '#f8fafc',
                  borderRadius: 'var(--radius-md)',
                  border: incident.is_severity_discrepancy
                    ? '1px solid #fca5a5'
                    : '1px solid #bae6fd',
                  position: 'relative',
                  overflow: 'hidden',
                }}
              >
                {/* Header */}
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Sparkles size={16} color="var(--accent-cyan)" />
                    <span style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-main)' }}>
                      AI Severity Triage Telemetry
                    </span>
                    <span
                      style={{
                        fontSize: '0.65rem',
                        fontWeight: 600,
                        textTransform: 'uppercase',
                        padding: '1px 6px',
                        borderRadius: '4px',
                        background: '#f1f5f9',
                        color: 'var(--text-dim)',
                      }}
                    >
                      Advisory Only
                    </span>
                  </div>
                  <span
                    style={{
                      fontSize: '0.75rem',
                      fontFamily: 'monospace',
                      color:
                        incident.ai_severity_status === 'COMPLETED'
                          ? 'var(--accent-emerald)'
                          : incident.ai_severity_status === 'FALLBACK'
                          ? 'var(--accent-amber)'
                          : 'var(--text-dim)',
                    }}
                  >
                    STATUS: {incident.ai_severity_status || 'NOT RUN'}
                  </span>
                </div>

                {/* Discrepancy Alert Banner */}
                {incident.is_severity_discrepancy && (
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.65rem 0.85rem',
                      marginBottom: '0.85rem',
                      background: '#fee2e2',
                      border: '1px solid #fca5a5',
                      borderRadius: 'var(--radius-sm)',
                      color: '#b91c1c',
                      fontSize: '0.8rem',
                      flexWrap: 'wrap',
                      gap: '0.5rem',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <AlertTriangle size={16} color="#dc2626" style={{ flexShrink: 0 }} />
                      <span>
                        <strong>Triage Discrepancy Flag:</strong> Citizen reported{' '}
                        <strong>{incident.severity}</strong>, but AI telemetry calculated{' '}
                        <strong>{incident.ai_suggested_severity || 'ELEVATED'}</strong>. Review priority alignment.
                      </span>
                    </div>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      style={{ fontSize: '0.72rem', padding: '2px 8px', whiteSpace: 'nowrap' }}
                      onClick={() => {
                        if (incident.ai_suggested_severity) {
                          setNewPriority(incident.ai_suggested_severity as IncidentSeverity)
                        }
                        setActiveTab('priority')
                      }}
                    >
                      Review & Override Priority
                    </button>
                  </div>
                )}

                {/* Grid Comparison */}
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
                    gap: '0.75rem',
                    marginBottom: '0.85rem',
                  }}
                >
                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Citizen Reported
                    </div>
                    <div style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)' }}>
                      {incident.severity}
                    </div>
                  </div>

                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      AI Suggested
                    </div>
                    <div
                      style={{
                        fontSize: '0.95rem',
                        fontWeight: 800,
                        color:
                          incident.ai_suggested_severity === 'CRITICAL'
                            ? '#dc2626'
                            : incident.ai_suggested_severity === 'HIGH'
                            ? '#ea580c'
                            : 'var(--accent-cyan)',
                      }}
                    >
                      {incident.ai_suggested_severity || 'PENDING'}
                    </div>
                  </div>

                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Operational Priority
                    </div>
                    <div
                      style={{
                        fontSize: '0.95rem',
                        fontWeight: 800,
                        color:
                          incident.operational_priority === 'CRITICAL'
                            ? '#dc2626'
                            : incident.operational_priority === 'HIGH'
                            ? '#ea580c'
                            : '#0284c7',
                      }}
                    >
                      {incident.operational_priority || incident.severity}
                    </div>
                  </div>

                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Confidence Score
                    </div>
                    <div style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent-emerald)' }}>
                      {incident.ai_severity_confidence !== null && incident.ai_severity_confidence !== undefined
                        ? `${Math.round(incident.ai_severity_confidence * 100)}%`
                        : 'N/A'}
                    </div>
                  </div>
                </div>

                {/* Reasoning & Diagnostic Factors */}
                {incident.ai_severity_reasoning && (
                  <div
                    style={{
                      fontSize: '0.8rem',
                      color: 'var(--text-muted)',
                      fontStyle: 'italic',
                      lineHeight: 1.4,
                      padding: '0.5rem 0.75rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                      borderLeft: '2px solid var(--accent-cyan)',
                      marginBottom: '0.6rem',
                    }}
                  >
                    "{incident.ai_severity_reasoning}"
                  </div>
                )}

                {/* Factor Chips */}
                {incident.ai_severity_factors && (
                  <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginTop: '0.5rem' }}>
                    {incident.ai_severity_factors.critical_safeguards_triggered?.map((crit: string, idx: number) => (
                      <span
                        key={`crit-${idx}`}
                        style={{
                          fontSize: '0.68rem',
                          padding: '2px 6px',
                          borderRadius: '4px',
                          background: '#fee2e2',
                          color: '#b91c1c',
                          fontWeight: 700,
                        }}
                      >
                        🚨 Critical: {crit}
                      </span>
                    ))}
                    {incident.ai_severity_factors.multimodal_cues?.map((cue: string, idx: number) => (
                      <span
                        key={`cue-${idx}`}
                        style={{
                          fontSize: '0.68rem',
                          padding: '2px 6px',
                          borderRadius: '4px',
                          background: '#e0f2fe',
                          color: '#0369a1',
                          fontWeight: 600,
                        }}
                      >
                        📷 Visual Cue: {cue}
                      </span>
                    ))}
                    {incident.ai_severity_factors.text_factors?.map((tf: string, idx: number) => (
                      <span
                        key={`tf-${idx}`}
                        style={{
                          fontSize: '0.68rem',
                          padding: '2px 6px',
                          borderRadius: '4px',
                          background: '#f1f5f9',
                          color: 'var(--text-muted)',
                        }}
                      >
                        {tf}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* Volunteer Demand & Matching Telemetry Card */}
              <div
                style={{
                  padding: '1.25rem',
                  background: '#f8fafc',
                  borderRadius: 'var(--radius-md)',
                  border:
                    incident.volunteer_matching_status === 'NO_CANDIDATES'
                      ? '1px solid #fca5a5'
                      : incident.volunteer_matching_status === 'FALLBACK_EXTENDED'
                      ? '1px solid #fde68a'
                      : '1px solid #a7f3d0',
                  position: 'relative',
                  overflow: 'hidden',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    marginBottom: '0.75rem',
                    flexWrap: 'wrap',
                    gap: '0.5rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Radio size={16} color="var(--accent-emerald)" />
                    <span style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-main)' }}>
                      Volunteer Demand & Matching Telemetry
                    </span>
                    <span
                      style={{
                        fontSize: '0.65rem',
                        fontWeight: 600,
                        textTransform: 'uppercase',
                        padding: '1px 6px',
                        borderRadius: '4px',
                        background:
                          incident.volunteer_matching_status === 'SUCCESS'
                            ? '#d1fae5'
                            : incident.volunteer_matching_status === 'FALLBACK_EXTENDED'
                            ? '#fef3c7'
                            : incident.volunteer_matching_status === 'NO_CANDIDATES'
                            ? '#fee2e2'
                            : '#f1f5f9',
                        color:
                          incident.volunteer_matching_status === 'SUCCESS'
                            ? '#047857'
                            : incident.volunteer_matching_status === 'FALLBACK_EXTENDED'
                            ? '#b45309'
                            : incident.volunteer_matching_status === 'NO_CANDIDATES'
                            ? '#b91c1c'
                            : 'var(--text-dim)',
                      }}
                    >
                      {incident.volunteer_matching_status || 'PENDING'}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    id="trigger-redispatch-tab-btn"
                    style={{
                      fontSize: '0.75rem',
                      padding: '0.25rem 0.6rem',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.35rem',
                    }}
                    onClick={() => setActiveTab('redispatch')}
                  >
                    <RefreshCw size={12} />
                    <span>Re-dispatch Nearest</span>
                  </button>
                </div>

                {/* Metrics Grid */}
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
                    gap: '0.75rem',
                    marginBottom: '0.85rem',
                  }}
                >
                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Predicted Demand
                    </div>
                    <div style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)' }}>
                      {incident.estimated_volunteers_needed ?? '—'} Unit(s)
                    </div>
                  </div>

                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Dispatched Responders
                    </div>
                    <div style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent-emerald)' }}>
                      {incident.dispatched_volunteers_count ?? 0} Alerted
                    </div>
                  </div>

                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Search Radius
                    </div>
                    <div style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent-cyan)' }}>
                      {incident.volunteer_matching_metadata?.search_radius_km ?? 15.0} km
                    </div>
                  </div>

                  <div
                    style={{
                      padding: '0.6rem 0.8rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '2px' }}>
                      Extended Radius Fallback
                    </div>
                    <div
                      style={{
                        fontSize: '0.95rem',
                        fontWeight: 800,
                        color: incident.volunteer_matching_metadata?.fallback_extended_radius_used
                          ? '#b45309'
                          : 'var(--text-dim)',
                      }}
                    >
                      {incident.volunteer_matching_metadata?.fallback_extended_radius_used
                        ? 'Activated (30 km)'
                        : 'Not Needed'}
                    </div>
                  </div>
                </div>

                {/* Demand formula breakdown if present */}
                {incident.volunteer_matching_metadata?.demand_breakdown?.breakdown && (
                  <div
                    style={{
                      fontSize: '0.8rem',
                      color: 'var(--text-muted)',
                      lineHeight: 1.4,
                      padding: '0.5rem 0.75rem',
                      background: '#f1f5f9',
                      borderRadius: 'var(--radius-sm)',
                      borderLeft: '2px solid var(--accent-emerald)',
                      marginBottom: '0.6rem',
                    }}
                  >
                    Calculation Rationale: {incident.volunteer_matching_metadata.demand_breakdown.breakdown}
                  </div>
                )}

                {/* Nearest Candidates Summary */}
                {incident.volunteer_matching_metadata?.candidates &&
                  incident.volunteer_matching_metadata.candidates.length > 0 && (
                    <div>
                      <div
                        style={{
                          fontSize: '0.75rem',
                          color: 'var(--text-dim)',
                          marginBottom: '0.35rem',
                          fontWeight: 600,
                        }}
                      >
                        Nearest Candidates Dispatched ({incident.volunteer_matching_metadata.candidates.length}):
                      </div>
                      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                        {incident.volunteer_matching_metadata.candidates.map((c, idx) => (
                          <div
                            key={`cand-${idx}`}
                            style={{
                              padding: '4px 8px',
                              background: '#f1f5f9',
                              border: '1px solid var(--border-subtle)',
                              borderRadius: 'var(--radius-sm)',
                              fontSize: '0.72rem',
                              display: 'flex',
                              gap: '0.4rem',
                              alignItems: 'center',
                            }}
                          >
                            <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>Unit #{idx + 1}</span>
                            <span style={{ color: 'var(--accent-cyan)' }}>{c.distance_km.toFixed(2)} km</span>
                            <span style={{ color: 'var(--text-dim)' }}>
                              ({c.active_assignments_count} active tasks)
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
              </div>

              {/* Active & Past Assignments */}
              <div>
                <h4 style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
                  Assigned Responders ({incident.assignments.length})
                </h4>
                {incident.assignments.length === 0 ? (
                  <div
                    style={{
                      padding: '1.5rem',
                      textAlign: 'center',
                      background: '#f8fafc',
                      borderRadius: 'var(--radius-md)',
                      color: 'var(--text-dim)',
                      fontSize: '0.85rem',
                    }}
                  >
                    No responders currently assigned. Switch to "Dispatch Volunteer" tab to deploy units.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {incident.assignments.map((assignment) => (
                      <div
                        key={assignment.id}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          padding: '0.75rem 1rem',
                          background: '#f8fafc',
                          borderRadius: 'var(--radius-md)',
                          border: '1px solid var(--border-subtle)',
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 600, fontSize: '0.875rem', color: 'var(--text-main)' }}>
                            {assignment.volunteer_name}
                          </div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                            Phone: {assignment.volunteer_phone || 'N/A'} &bull; Assigned:{' '}
                            {new Date(assignment.assigned_at).toLocaleTimeString()}
                          </div>
                          {assignment.notes && (
                            <div style={{ fontSize: '0.75rem', color: 'var(--accent-cyan)', marginTop: '2px' }}>
                              Note: {assignment.notes}
                            </div>
                          )}
                        </div>
                        <StatusBadge status={assignment.status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB: DISPATCH VOLUNTEER */}
          {activeTab === 'dispatch' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div>
                <label className="form-label" htmlFor="dispatch-volunteer-select">
                  Select Available Responder
                </label>
                <select
                  id="dispatch-volunteer-select"
                  className="form-select"
                  value={selectedVolunteerId}
                  onChange={(e) => setSelectedVolunteerId(e.target.value)}
                >
                  <option value="">-- Choose an available volunteer --</option>
                  {volunteersData?.items
                    ?.filter((v) => v.is_available && v.is_user_active)
                    ?.map((vol) => (
                      <option key={vol.id} value={vol.id}>
                        {vol.full_name} ({vol.phone_number}) — {vol.active_assignments_count} Active Task(s)
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label className="form-label" htmlFor="dispatch-notes">
                  Operational Dispatch Notes (Optional)
                </label>
                <input
                  id="dispatch-notes"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Approach from North gate, bring first aid kit"
                  value={dispatchNotes}
                  onChange={(e) => setDispatchNotes(e.target.value)}
                />
              </div>

              <div>
                <label className="form-label" htmlFor="dispatch-reason">
                  Administrative Reason / Justification
                </label>
                <input
                  id="dispatch-reason"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Proximity and critical medical severity requirement"
                  value={dispatchReason}
                  onChange={(e) => setDispatchReason(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setActiveTab('info')}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  id="dispatch-confirm-btn"
                  className="btn btn-primary"
                  disabled={!selectedVolunteerId || dispatchMutation.isPending}
                  onClick={() => dispatchMutation.mutate()}
                >
                  <UserPlus size={16} />
                  <span>{dispatchMutation.isPending ? 'Dispatching...' : 'Confirm Dispatch'}</span>
                </button>
              </div>
            </div>
          )}

          {/* TAB: RE-DISPATCH NEAREST VOLUNTEERS */}
          {activeTab === 'redispatch' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div
                style={{
                  padding: '0.85rem',
                  background: '#ecfdf5',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid #a7f3d0',
                  fontSize: '0.8rem',
                  color: 'var(--text-muted)',
                  lineHeight: 1.5,
                }}
              >
                <div
                  style={{
                    fontWeight: 600,
                    color: 'var(--text-main)',
                    marginBottom: '0.25rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                  }}
                >
                  <Radio size={14} color="var(--accent-emerald)" />
                  Automated Nearest-N Re-dispatch Engine
                </div>
                Searches for additional available volunteers ordered by Haversine distance from the incident location. Previously contacted volunteers are strictly excluded to prevent duplicate alert fatigue. All re-dispatch actions are recorded in the audit trail.
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <label className="form-label" htmlFor="redispatch-count">
                    Additional Volunteers Needed
                  </label>
                  <input
                    id="redispatch-count"
                    type="number"
                    min={1}
                    max={20}
                    className="form-input"
                    value={redispatchCount}
                    onChange={(e) => setRedispatchCount(Math.max(1, parseInt(e.target.value) || 1))}
                  />
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                    Current Dispatched: {incident.dispatched_volunteers_count ?? 0}
                  </div>
                </div>

                <div>
                  <label className="form-label" htmlFor="redispatch-radius">
                    Search Radius (km)
                  </label>
                  <input
                    id="redispatch-radius"
                    type="number"
                    min={1}
                    max={100}
                    step={1}
                    className="form-input"
                    value={redispatchRadius}
                    onChange={(e) => setRedispatchRadius(Math.max(1, parseFloat(e.target.value) || 15))}
                  />
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                    Default: 15 km (Extended: 30 km)
                  </div>
                </div>
              </div>

              <div>
                <label className="form-label" htmlFor="redispatch-reason">
                  Administrative Reason / Justification *
                </label>
                <input
                  id="redispatch-reason"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Incident escalated; surge support requested on ground"
                  value={redispatchReason}
                  onChange={(e) => setRedispatchReason(e.target.value)}
                />
              </div>

              <div>
                <label className="form-label" htmlFor="redispatch-notes">
                  Operational Notes (Optional)
                </label>
                <input
                  id="redispatch-notes"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Report to primary triage station on arrival"
                  value={redispatchNotes}
                  onChange={(e) => setRedispatchNotes(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setActiveTab('info')}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  id="redispatch-confirm-btn"
                  className="btn btn-primary"
                  disabled={!redispatchReason.trim() || redispatchCount < 1 || redispatchMutation.isPending}
                  onClick={() => redispatchMutation.mutate()}
                >
                  <Send size={16} />
                  <span>{redispatchMutation.isPending ? 'Re-dispatching...' : 'Dispatch Additional Units'}</span>
                </button>
              </div>
            </div>
          )}

          {/* TAB: OPERATIONAL PRIORITY OVERRIDE */}
          {activeTab === 'priority' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div
                style={{
                  padding: '0.85rem',
                  background: '#eff6ff',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid #bfdbfe',
                  fontSize: '0.8rem',
                  color: 'var(--text-muted)',
                  lineHeight: 1.5,
                }}
              >
                <strong style={{ color: 'var(--text-main)' }}>Advisory AI Policy:</strong> Operational priority determines queue ordering, dispatcher escalation SLAs, and responder dispatch thresholds. The citizen's originally reported severity (<strong>{incident.severity}</strong>) is immutable and preserved for compliance and audit transparency.
              </div>

              <div>
                <label className="form-label" htmlFor="override-priority-select">
                  Target Operational Priority
                </label>
                <select
                  id="override-priority-select"
                  className="form-select"
                  value={newPriority}
                  onChange={(e) => setNewPriority(e.target.value as IncidentSeverity)}
                >
                  <option value="LOW">LOW (Standard non-urgent response)</option>
                  <option value="MEDIUM">MEDIUM (Moderate urgency, standard SLA)</option>
                  <option value="HIGH">HIGH (Urgent priority dispatch)</option>
                  <option value="CRITICAL">CRITICAL (Immediate life-safety escalation / SOS level)</option>
                </select>
              </div>

              <div>
                <label className="form-label" htmlFor="override-priority-reason">
                  Administrative Reason / Justification (Mandatory for Audit Trail)
                </label>
                <textarea
                  id="override-priority-reason"
                  className="form-textarea"
                  rows={3}
                  placeholder="e.g. Verified with citizen on phone: smoke inhaled, unconscious individual reported on scene"
                  value={priorityReason}
                  onChange={(e) => setPriorityReason(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setActiveTab('info')}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  id="priority-override-confirm-btn"
                  className="btn btn-primary"
                  disabled={priorityMutation.isPending || !priorityReason.trim()}
                  onClick={() => priorityMutation.mutate()}
                >
                  <ShieldCheck size={16} />
                  <span>{priorityMutation.isPending ? 'Updating Priority...' : 'Apply Priority Override'}</span>
                </button>
              </div>
            </div>
          )}

          {/* TAB: STATUS OVERRIDE */}
          {activeTab === 'status' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div>
                <label className="form-label" htmlFor="override-status-select">
                  Target Status
                </label>
                <select
                  id="override-status-select"
                  className="form-select"
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value as IncidentStatus)}
                >
                  <option value="PENDING">PENDING (Awaiting dispatch)</option>
                  <option value="ASSIGNED">ASSIGNED (Responders notified)</option>
                  <option value="IN_PROGRESS">IN_PROGRESS (On scene action)</option>
                  <option value="RESOLVED">RESOLVED (Mission completed)</option>
                  <option value="CANCELLED">CANCELLED (False alarm / Aborted)</option>
                </select>
              </div>

              <div>
                <label className="form-label" htmlFor="override-status-reason">
                  Reason for Override (Recorded in Audit Trail)
                </label>
                <textarea
                  id="override-status-reason"
                  className="form-textarea"
                  rows={3}
                  placeholder="e.g. Verified resolution with on-site first responder unit"
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setActiveTab('info')}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  id="status-override-confirm-btn"
                  className="btn btn-primary"
                  disabled={statusMutation.isPending}
                  onClick={() => statusMutation.mutate()}
                >
                  <ShieldCheck size={16} />
                  <span>{statusMutation.isPending ? 'Updating...' : 'Apply Status Override'}</span>
                </button>
              </div>
            </div>
          )}

          {/* TAB: AUDIT TRAIL */}
          {activeTab === 'audit' && (
            <div>
              {incident.audit_logs.length === 0 ? (
                <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-dim)', fontSize: '0.85rem' }}>
                  No administrative overrides recorded for this incident yet.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                  {incident.audit_logs.map((log) => (
                    <div
                      key={log.id}
                      style={{
                        padding: '0.75rem',
                        background: '#f8fafc',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--border-subtle)',
                        fontSize: '0.8rem',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                        <span style={{ fontWeight: 600, color: 'var(--primary)' }}>{log.action}</span>
                        <span style={{ color: 'var(--text-dim)' }}>
                          {new Date(log.created_at).toLocaleString()}
                        </span>
                      </div>
                      <div style={{ color: 'var(--text-muted)' }}>
                        Admin: <strong style={{ color: 'var(--text-main)' }}>{log.admin_name}</strong>
                      </div>
                      {log.reason && (
                        <div style={{ color: 'var(--accent-amber)', marginTop: '2px' }}>
                          Reason: {log.reason}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </Modal>
  )
}
