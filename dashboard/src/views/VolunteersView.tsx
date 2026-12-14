import React, { useState } from 'react'
import {
  Eye,
  Power,
  RefreshCw,
  Search,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Modal } from '../components/Modal'
import { StatusBadge } from '../components/StatusBadge'
import { apiService } from '../services/api'
import type { AdminVolunteerDetail, AdminVolunteerListItem } from '../types/admin'

interface VolunteersViewProps {
  onSuccessToast?: (msg: string) => void
  onErrorToast?: (msg: string) => void
}

export const VolunteersView: React.FC<VolunteersViewProps> = ({
  onSuccessToast,
  onErrorToast,
}) => {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [availabilityFilter, setAvailabilityFilter] = useState<string>('')
  const [page, setPage] = useState(1)

  // Inspection modal
  const [selectedVolunteerId, setSelectedVolunteerId] = useState<string | null>(null)

  // Availability toggle modal
  const [toggleVolunteer, setToggleVolunteer] = useState<AdminVolunteerListItem | null>(null)
  const [toggleReason, setToggleReason] = useState('')

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ['admin_volunteers', { search, availabilityFilter, page }],
    queryFn: () =>
      apiService.getVolunteers({
        search: search.trim() || undefined,
        is_available:
          availabilityFilter === 'AVAILABLE'
            ? true
            : availabilityFilter === 'BUSY'
            ? false
            : undefined,
        page,
        page_size: 15,
      }),
    refetchInterval: 10000,
  })

  // Volunteer Detail Query
  const { data: detailData, isLoading: isDetailLoading } = useQuery<AdminVolunteerDetail>({
    queryKey: ['admin_volunteer_detail', selectedVolunteerId],
    queryFn: () => apiService.getVolunteerDetail(selectedVolunteerId!),
    enabled: !!selectedVolunteerId,
  })

  // Availability Mutation
  const toggleMutation = useMutation({
    mutationFn: () =>
      apiService.updateVolunteerAvailability(toggleVolunteer!.id, {
        is_available: !toggleVolunteer!.is_available,
        reason: toggleReason || 'Availability overridden by command center administrator',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin_volunteers'] })
      queryClient.invalidateQueries({ queryKey: ['admin_overview_stats'] })
      onSuccessToast?.(
        `Volunteer status updated to ${!toggleVolunteer!.is_available ? 'AVAILABLE' : 'BUSY'}.`
      )
      setToggleVolunteer(null)
      setToggleReason('')
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to update availability'
      onErrorToast?.(msg)
    },
  })

  return (
    <div>
      {/* View Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1.5rem',
        }}
      >
        <div>
          <h2
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: '1.75rem',
              fontWeight: 800,
              color: 'var(--text-main)',
            }}
          >
            Volunteer Responder Fleet
          </h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Coordinate active first responders, monitor real-time readiness status, and inspect field assignments.
          </p>
        </div>

        <button
          onClick={() => refetch()}
          className="btn btn-secondary btn-sm"
          disabled={isFetching}
        >
          <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
          <span>Refresh Fleet</span>
        </button>
      </div>

      {/* Filter Bar */}
      <div
        className="glass-card"
        style={{
          padding: '1.25rem',
          marginBottom: '1.5rem',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '1rem',
          alignItems: 'end',
        }}
      >
        <div>
          <label className="form-label" htmlFor="filter-vol-search">
            Search Volunteer Name / Phone
          </label>
          <div style={{ position: 'relative' }}>
            <input
              id="filter-vol-search"
              type="text"
              className="form-input"
              placeholder="e.g. John or +9198..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
            />
            <Search
              size={15}
              color="var(--text-dim)"
              style={{ position: 'absolute', right: '10px', top: '50%', transform: 'translateY(-50%)' }}
            />
          </div>
        </div>

        <div>
          <label className="form-label" htmlFor="filter-vol-avail">
            Availability Status
          </label>
          <select
            id="filter-vol-avail"
            className="form-select"
            value={availabilityFilter}
            onChange={(e) => {
              setAvailabilityFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Fleet Units</option>
            <option value="AVAILABLE">Available for Dispatch</option>
            <option value="BUSY">Busy / Off Duty</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="glass-card" style={{ padding: '0' }}>
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Responder</th>
                <th>Contact (Masked)</th>
                <th>Availability</th>
                <th>Account Status</th>
                <th>Active Missions</th>
                <th>Total Missions</th>
                <th>Current Coordinates</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={8} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
                    Loading volunteer registry...
                  </td>
                </tr>
              )}
              {!isLoading && data?.items?.length === 0 && (
                <tr>
                  <td colSpan={8} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
                    No volunteer records match the criteria.
                  </td>
                </tr>
              )}
              {data?.items?.map((vol) => (
                <tr key={vol.id}>
                  <td>
                    <div style={{ fontWeight: 600, color: 'var(--text-main)' }}>{vol.full_name}</div>
                  </td>
                  <td style={{ fontFamily: 'monospace', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    {vol.phone_number_masked || vol.phone_number}
                  </td>
                  <td>
                    <StatusBadge status={vol.is_available ? 'AVAILABLE' : 'BUSY'} />
                  </td>
                  <td>
                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        color: vol.is_user_active ? 'var(--accent-emerald)' : 'var(--text-dim)',
                      }}
                    >
                      {vol.is_user_active ? 'ACTIVE' : 'DEACTIVATED'}
                    </span>
                  </td>
                  <td>
                    <span
                      style={{
                        fontWeight: 600,
                        color: vol.active_assignments_count > 0 ? 'var(--accent-amber)' : 'var(--text-dim)',
                      }}
                    >
                      {vol.active_assignments_count} active
                    </span>
                  </td>
                  <td>
                    <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                      {vol.completed_assignments_count ?? vol.total_assignments_count ?? 0}
                    </span>
                  </td>
                  <td style={{ fontSize: '0.75rem', fontFamily: 'monospace', color: 'var(--text-dim)' }}>
                    {vol.current_latitude && vol.current_longitude
                      ? `${vol.current_latitude.toFixed(4)}, ${vol.current_longitude.toFixed(4)}`
                      : 'No GPS reported'}
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    <div style={{ display: 'inline-flex', gap: '0.4rem' }}>
                      <button
                        onClick={() => setSelectedVolunteerId(vol.id)}
                        className="btn btn-secondary btn-sm"
                        title="View detailed dossier"
                        id={`btn-vol-dossier-${vol.id}`}
                      >
                        <Eye size={13} />
                        <span>Dossier</span>
                      </button>
                      <button
                        onClick={() => setToggleVolunteer(vol)}
                        className="btn btn-secondary btn-sm"
                        title="Toggle availability"
                        id={`btn-vol-toggle-${vol.id}`}
                        style={{
                          color: vol.is_available ? 'var(--accent-amber)' : 'var(--accent-emerald)',
                        }}
                      >
                        <Power size={13} />
                        <span>{vol.is_available ? 'Set Busy' : 'Set Available'}</span>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Volunteer Dossier Modal */}
      <Modal
        isOpen={!!selectedVolunteerId}
        onClose={() => setSelectedVolunteerId(null)}
        title={detailData ? `Responder Dossier: ${detailData.full_name}` : 'Loading Dossier...'}
        maxWidth="720px"
      >
        {isDetailLoading && (
          <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-dim)' }}>
            Retrieving service history and confidential details...
          </div>
        )}
        {detailData && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                gap: '1rem',
                padding: '1rem',
                background: '#f8fafc',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border-subtle)',
              }}
            >
              <div>
                <span className="form-label">Unmasked Phone Number</span>
                <span style={{ fontWeight: 600, color: 'var(--text-main)', fontSize: '0.95rem' }}>
                  {detailData.phone_number}
                </span>
              </div>
              <div>
                <span className="form-label">Email Address</span>
                <span style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                  {detailData.email || 'None provided'}
                </span>
              </div>
              <div>
                <span className="form-label">Current Availability</span>
                <StatusBadge status={detailData.is_available ? 'AVAILABLE' : 'BUSY'} />
              </div>
              <div>
                <span className="form-label">Total Completed Missions</span>
                <span style={{ fontWeight: 700, color: 'var(--accent-emerald)', fontSize: '1.1rem' }}>
                  {detailData.completed_assignments_count ?? detailData.total_assignments_count ?? 0}
                </span>
              </div>
            </div>

            {/* Recent Missions Table */}
            <div>
              {(() => {
                const missions = detailData.assignments || detailData.recent_assignments || []
                return (
                  <>
                    <h4 style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
                      Operational Assignments ({missions.length})
                    </h4>
                    {missions.length === 0 ? (
                      <div style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-dim)', fontSize: '0.85rem' }}>
                        No mission assignments logged for this responder yet.
                      </div>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        {missions.map((assignment) => (
                          <div
                            key={assignment.id}
                            style={{
                              padding: '0.75rem',
                              background: '#f8fafc',
                              borderRadius: 'var(--radius-md)',
                              border: '1px solid var(--border-subtle)',
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                            }}
                          >
                            <div>
                              <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>
                                Assigned: {new Date(assignment.assigned_at).toLocaleString()}
                              </div>
                              {assignment.notes && (
                                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                                  Notes: {assignment.notes}
                                </div>
                              )}
                            </div>
                            <StatusBadge status={assignment.status} />
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                )
              })()}
            </div>

            {/* Audit Logs */}
            {detailData.audit_logs.length > 0 && (
              <div>
                <h4 style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                  Administrative Overrides Log
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {detailData.audit_logs.map((log) => (
                    <div
                      key={log.id}
                      style={{
                        padding: '0.5rem 0.75rem',
                        background: '#f8fafc',
                        border: '1px solid var(--border-subtle)',
                        borderRadius: 'var(--radius-sm)',
                        fontSize: '0.75rem',
                      }}
                    >
                      <strong style={{ color: 'var(--primary)' }}>{log.action}</strong> by{' '}
                      <span style={{ color: 'var(--text-main)' }}>{log.admin_name}</span> &bull;{' '}
                      {new Date(log.created_at).toLocaleString()}
                      {log.reason && <div style={{ color: 'var(--accent-amber)' }}>Reason: {log.reason}</div>}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Toggle Availability Confirmation Modal */}
      <Modal
        isOpen={!!toggleVolunteer}
        onClose={() => setToggleVolunteer(null)}
        title="Override Volunteer Availability"
        maxWidth="500px"
      >
        {toggleVolunteer && (
          <div>
            <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)', marginBottom: '1.25rem', lineHeight: 1.5 }}>
              Are you sure you want to change <strong>{toggleVolunteer.full_name}</strong>'s availability from{' '}
              <strong style={{ color: toggleVolunteer.is_available ? 'var(--accent-emerald)' : 'var(--text-dim)' }}>
                {toggleVolunteer.is_available ? 'AVAILABLE' : 'BUSY'}
              </strong>{' '}
              to{' '}
              <strong style={{ color: !toggleVolunteer.is_available ? 'var(--accent-emerald)' : 'var(--text-dim)' }}>
                {!toggleVolunteer.is_available ? 'AVAILABLE' : 'BUSY'}
              </strong>
              ?
            </p>

            <div style={{ marginBottom: '1.5rem' }}>
              <label className="form-label" htmlFor="toggle-vol-reason">
                Reason for Administrative Override (Audit Logged)
              </label>
              <input
                id="toggle-vol-reason"
                type="text"
                className="form-input"
                placeholder="e.g. Verbal request by responder during shift change"
                value={toggleReason}
                onChange={(e) => setToggleReason(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setToggleVolunteer(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                id="btn-confirm-toggle-availability"
                className="btn btn-primary"
                disabled={toggleMutation.isPending}
                onClick={() => toggleMutation.mutate()}
              >
                {toggleMutation.isPending ? 'Updating...' : 'Confirm Override'}
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
