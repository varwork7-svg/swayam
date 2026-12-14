import React, { useState } from 'react'
import {
  Eye,
  Phone,
  Power,
  RefreshCw,
  Search,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Modal } from '../components/Modal'
import { StatusBadge } from '../components/StatusBadge'
import { useAuth } from '../context/AuthContext'
import { apiService } from '../services/api'
import type { AdminUserDetail, AdminUserListItem, UserRole } from '../types/admin'

interface UsersViewProps {
  onSuccessToast?: (msg: string) => void
  onErrorToast?: (msg: string) => void
}

export const UsersView: React.FC<UsersViewProps> = ({ onSuccessToast, onErrorToast }) => {
  const { user: currentAdmin } = useAuth()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState<string>('')
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [page, setPage] = useState(1)

  // Modals
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null)
  const [toggleUser, setToggleUser] = useState<AdminUserListItem | null>(null)
  const [toggleReason, setToggleReason] = useState('')

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ['admin_users', { search, roleFilter, statusFilter, page }],
    queryFn: () =>
      apiService.getUsers({
        search: search.trim() || undefined,
        role: (roleFilter as UserRole) || undefined,
        is_active: statusFilter === 'ACTIVE' ? true : statusFilter === 'INACTIVE' ? false : undefined,
        page,
        page_size: 15,
      }),
    refetchInterval: 10000,
  })

  // User Detail Query
  const { data: userDetail, isLoading: isDetailLoading } = useQuery<AdminUserDetail>({
    queryKey: ['admin_user_detail', selectedUserId],
    queryFn: () => apiService.getUserDetail(selectedUserId!),
    enabled: !!selectedUserId,
  })

  // Status Mutation
  const statusMutation = useMutation({
    mutationFn: () =>
      apiService.updateUserStatus(toggleUser!.id, {
        is_active: !toggleUser!.is_active,
        reason: toggleReason || 'Account status toggled by admin command center',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin_users'] })
      queryClient.invalidateQueries({ queryKey: ['admin_overview_stats'] })
      onSuccessToast?.(
        `User ${toggleUser!.full_name} status updated to ${!toggleUser!.is_active ? 'ACTIVE' : 'DEACTIVATED'}.`
      )
      setToggleUser(null)
      setToggleReason('')
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to update account status'
      onErrorToast?.(msg)
    },
  })

  return (
    <div>
      {/* Title */}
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
            Citizen & User Directory
          </h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Comprehensive directory of registered citizens, volunteer credentials, emergency contacts, and administrative roles.
          </p>
        </div>

        <button
          onClick={() => refetch()}
          className="btn btn-secondary btn-sm"
          disabled={isFetching}
        >
          <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
          <span>Refresh Directory</span>
        </button>
      </div>

      {/* Filter Bar */}
      <div
        className="glass-card"
        style={{
          padding: '1.25rem',
          marginBottom: '1.5rem',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '1rem',
          alignItems: 'end',
        }}
      >
        <div>
          <label className="form-label" htmlFor="filter-user-search">
            Search Name / Phone / Email
          </label>
          <div style={{ position: 'relative' }}>
            <input
              id="filter-user-search"
              type="text"
              className="form-input"
              placeholder="e.g. Jane Doe or +9198..."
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
          <label className="form-label" htmlFor="filter-user-role">
            Role Classification
          </label>
          <select
            id="filter-user-role"
            className="form-select"
            value={roleFilter}
            onChange={(e) => {
              setRoleFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Roles</option>
            <option value="CITIZEN">Citizen</option>
            <option value="VOLUNTEER">Volunteer</option>
            <option value="ADMIN">Administrator</option>
          </select>
        </div>

        <div>
          <label className="form-label" htmlFor="filter-user-status">
            Account Status
          </label>
          <select
            id="filter-user-status"
            className="form-select"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Active Accounts</option>
            <option value="INACTIVE">Deactivated Accounts</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="glass-card" style={{ padding: '0' }}>
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>User Full Name</th>
                <th>Phone (Masked)</th>
                <th>Email</th>
                <th>Role</th>
                <th>Status</th>
                <th>Emergency Contacts</th>
                <th>Reported Incidents</th>
                <th>Joined</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={9} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
                    Loading citizen registry...
                  </td>
                </tr>
              )}
              {!isLoading && data?.items?.length === 0 && (
                <tr>
                  <td colSpan={9} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
                    No user accounts match the search criteria.
                  </td>
                </tr>
              )}
              {data?.items?.map((user) => {
                const isSelf = currentAdmin?.id === user.id
                return (
                  <tr key={user.id}>
                    <td>
                      <div style={{ fontWeight: 600, color: 'var(--text-main)' }}>
                        {user.full_name}
                        {isSelf && (
                          <span
                            style={{
                              marginLeft: '0.5rem',
                              fontSize: '0.65rem',
                              padding: '0.1rem 0.4rem',
                              background: 'var(--primary-glow)',
                              borderRadius: '4px',
                              color: 'var(--primary)',
                            }}
                          >
                            YOU
                          </span>
                        )}
                      </div>
                    </td>
                    <td style={{ fontFamily: 'monospace', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      {user.phone_number_masked || user.phone_number}
                    </td>
                    <td style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>
                      {user.email || '—'}
                    </td>
                    <td>
                      <span
                        className="badge"
                        style={{
                          background:
                            user.role === 'ADMIN'
                              ? '#ffedd5'
                              : user.role === 'VOLUNTEER'
                              ? '#e0f2fe'
                              : '#f1f5f9',
                          color:
                            user.role === 'ADMIN'
                              ? '#c2410c'
                              : user.role === 'VOLUNTEER'
                              ? '#0369a1'
                              : 'var(--text-muted)',
                        }}
                      >
                        {user.role}
                      </span>
                    </td>
                    <td>
                      <StatusBadge status={user.is_active ? 'ACTIVE' : 'INACTIVE'} />
                    </td>
                    <td>
                      <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                        {user.emergency_contacts_count}
                      </span>
                    </td>
                    <td>
                      <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                        {user.reported_incidents_count}
                      </span>
                    </td>
                    <td style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                      {new Date(user.created_at).toLocaleDateString()}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '0.4rem' }}>
                        <button
                          onClick={() => setSelectedUserId(user.id)}
                          className="btn btn-secondary btn-sm"
                          id={`btn-user-inspect-${user.id}`}
                          title="View user details & emergency contacts"
                        >
                          <Eye size={13} />
                          <span>Inspect</span>
                        </button>
                        <button
                          onClick={() => setToggleUser(user)}
                          disabled={isSelf && user.is_active}
                          className="btn btn-secondary btn-sm"
                          id={`btn-user-toggle-${user.id}`}
                          title={
                            isSelf && user.is_active
                              ? 'Administrators cannot deactivate their own account'
                              : user.is_active
                              ? 'Deactivate account'
                              : 'Activate account'
                          }
                          style={{
                            color: user.is_active ? 'var(--accent-rose)' : 'var(--accent-emerald)',
                            opacity: isSelf && user.is_active ? 0.3 : 1,
                          }}
                        >
                          <Power size={13} />
                          <span>{user.is_active ? 'Deactivate' : 'Activate'}</span>
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* User Details Modal */}
      <Modal
        isOpen={!!selectedUserId}
        onClose={() => setSelectedUserId(null)}
        title={userDetail ? `User Account: ${userDetail.full_name}` : 'Loading Profile...'}
        maxWidth="680px"
      >
        {isDetailLoading && (
          <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-dim)' }}>
            Retrieving account records and emergency contacts...
          </div>
        )}
        {userDetail && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* Account Info Card */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                gap: '1rem',
                padding: '1rem',
                background: '#f8fafc',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border-subtle)',
              }}
            >
              <div>
                <span className="form-label">Unmasked Phone</span>
                <span style={{ fontWeight: 600, color: 'var(--text-main)', fontSize: '0.95rem' }}>
                  {userDetail.phone_number}
                </span>
              </div>
              <div>
                <span className="form-label">Email Address</span>
                <span style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                  {userDetail.email || 'None registered'}
                </span>
              </div>
              <div>
                <span className="form-label">Role</span>
                <span style={{ fontWeight: 600, color: 'var(--primary)', fontSize: '0.9rem' }}>
                  {userDetail.role}
                </span>
              </div>
              <div>
                <span className="form-label">Account Status</span>
                <StatusBadge status={userDetail.is_active ? 'ACTIVE' : 'INACTIVE'} />
              </div>
            </div>

            {/* Emergency Contacts List */}
            <div>
              <h4 style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
                Emergency Contacts ({userDetail.emergency_contacts.length})
              </h4>
              {userDetail.emergency_contacts.length === 0 ? (
                <div style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-dim)', fontSize: '0.85rem' }}>
                  No emergency contacts configured on this citizen account.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  {userDetail.emergency_contacts.map((contact) => (
                    <div
                      key={contact.id}
                      style={{
                        padding: '0.75rem 1rem',
                        background: '#f8fafc',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--border-subtle)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                      }}
                    >
                      <div>
                        <div style={{ fontWeight: 600, color: 'var(--text-main)', fontSize: '0.875rem' }}>
                          {contact.name}
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                          Relationship: {contact.relationship || 'Not specified'}
                        </div>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: 'var(--accent-emerald)', fontSize: '0.85rem', fontWeight: 600 }}>
                        <Phone size={14} />
                        <span>{contact.phone_number}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Audit Logs */}
            {userDetail.audit_logs.length > 0 && (
              <div>
                <h4 style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                  Administrative History
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {userDetail.audit_logs.map((log) => (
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

      {/* Account Status Toggle Modal */}
      <Modal
        isOpen={!!toggleUser}
        onClose={() => setToggleUser(null)}
        title="Update Account Active Status"
        maxWidth="500px"
      >
        {toggleUser && (
          <div>
            <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)', marginBottom: '1.25rem', lineHeight: 1.5 }}>
              Are you sure you want to change <strong>{toggleUser.full_name}</strong>'s account status to{' '}
              <strong style={{ color: !toggleUser.is_active ? 'var(--accent-emerald)' : 'var(--accent-rose)' }}>
                {!toggleUser.is_active ? 'ACTIVE' : 'DEACTIVATED'}
              </strong>
              ?
            </p>

            <div style={{ marginBottom: '1.5rem' }}>
              <label className="form-label" htmlFor="toggle-user-reason">
                Reason for Status Change (Audit Logged)
              </label>
              <input
                id="toggle-user-reason"
                type="text"
                className="form-input"
                placeholder="e.g. Identity verification completed or suspected abuse"
                value={toggleReason}
                onChange={(e) => setToggleReason(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setToggleUser(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                id="btn-confirm-toggle-user-status"
                className="btn btn-primary"
                disabled={statusMutation.isPending}
                onClick={() => statusMutation.mutate()}
              >
                {statusMutation.isPending ? 'Updating...' : 'Confirm Status Update'}
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
