import React, { useState } from 'react'
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Eye,
  Filter,
  RefreshCw,
  Search,
  Sparkles,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { StatusBadge } from '../components/StatusBadge'
import { apiService } from '../services/api'
import { getIncidentCategory, getIncidentTrackingId, type IncidentStatus, type IncidentType } from '../types/admin'

interface IncidentsViewProps {
  onInspectIncident: (incidentId: string) => void
}

export const IncidentsView: React.FC<IncidentsViewProps> = ({ onInspectIncident }) => {
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [typeFilter, setTypeFilter] = useState<string>('')
  const [isSosOnly, setIsSosOnly] = useState<boolean>(false)
  const [discrepancyOnly, setDiscrepancyOnly] = useState<boolean>(false)
  const [page, setPage] = useState<number>(1)
  const pageSize = 15

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ['admin_incidents', { search, statusFilter, typeFilter, isSosOnly, page }],
    queryFn: () =>
      apiService.getIncidents({
        search: search.trim() || undefined,
        status: (statusFilter as IncidentStatus) || undefined,
        type: (typeFilter as IncidentType) || undefined,
        is_sos: isSosOnly ? true : undefined,
        page,
        page_size: pageSize,
      }),
    refetchInterval: 10000,
  })

  const resetFilters = () => {
    setSearch('')
    setStatusFilter('')
    setTypeFilter('')
    setIsSosOnly(false)
    setDiscrepancyOnly(false)
    setPage(1)
  }

  const displayedItems = discrepancyOnly
    ? data?.items?.filter((i) => i.is_severity_discrepancy)
    : data?.items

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
            Incident Command & Dispatch
          </h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Browse, filter, inspect, and dispatch responders to emergency calls across all jurisdictions.
          </p>
        </div>

        <button
          onClick={() => refetch()}
          className="btn btn-secondary btn-sm"
          disabled={isFetching}
        >
          <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
          <span>Refresh List</span>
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
        {/* Search Input */}
        <div>
          <label className="form-label" htmlFor="filter-incident-search">
            Search Tracking / Title / Address
          </label>
          <div style={{ position: 'relative' }}>
            <input
              id="filter-incident-search"
              type="text"
              className="form-input"
              placeholder="e.g. INC-2026 or Downtown"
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

        {/* Status Filter */}
        <div>
          <label className="form-label" htmlFor="filter-incident-status">
            Filter Status
          </label>
          <select
            id="filter-incident-status"
            className="form-select"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Statuses</option>
            <option value="PENDING">PENDING</option>
            <option value="ASSIGNED">ASSIGNED</option>
            <option value="IN_PROGRESS">IN_PROGRESS</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="CANCELLED">CANCELLED</option>
          </select>
        </div>

        {/* Type Filter */}
        <div>
          <label className="form-label" htmlFor="filter-incident-type">
            Incident Category
          </label>
          <select
            id="filter-incident-type"
            className="form-select"
            value={typeFilter}
            onChange={(e) => {
              setTypeFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Categories</option>
            <option value="MEDICAL">MEDICAL</option>
            <option value="FIRE">FIRE</option>
            <option value="ACCIDENT">ACCIDENT</option>
            <option value="NATURAL_DISASTER">NATURAL_DISASTER</option>
            <option value="OTHER">OTHER</option>
          </select>
        </div>

        {/* SOS Toggle, AI Discrepancy Toggle & Reset */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
          <label
            htmlFor="filter-incident-sos"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer',
              fontSize: '0.875rem',
              color: isSosOnly ? 'var(--accent-rose)' : 'var(--text-muted)',
              fontWeight: 600,
            }}
          >
            <input
              id="filter-incident-sos"
              type="checkbox"
              checked={isSosOnly}
              onChange={(e) => {
                setIsSosOnly(e.target.checked)
                setPage(1)
              }}
              style={{ accentColor: 'var(--accent-crimson)', width: '16px', height: '16px' }}
            />
            <span>SOS Only</span>
          </label>

          <label
            htmlFor="filter-incident-discrepancy"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer',
              fontSize: '0.875rem',
              color: discrepancyOnly ? '#dc2626' : 'var(--text-muted)',
              fontWeight: 600,
            }}
          >
            <input
              id="filter-incident-discrepancy"
              type="checkbox"
              checked={discrepancyOnly}
              onChange={(e) => {
                setDiscrepancyOnly(e.target.checked)
              }}
              style={{ accentColor: '#dc2626', width: '16px', height: '16px' }}
            />
            <span>AI Discrepancy Only</span>
          </label>

          <button
            onClick={resetFilters}
            className="btn btn-secondary btn-sm"
            style={{ marginLeft: 'auto' }}
          >
            <Filter size={13} />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="glass-card" style={{ padding: '0' }}>
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Tracking #</th>
                <th>Title & Location</th>
                <th>Category</th>
                <th>Priority & Triage</th>
                <th>Status</th>
                <th>Reporter</th>
                <th>Assigned Units</th>
                <th>Logged At</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={9} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
                    Loading incident ledger...
                  </td>
                </tr>
              )}
              {!isLoading && (!displayedItems || displayedItems.length === 0) && (
                <tr>
                  <td colSpan={9} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
                    No incident records match the selected filter criteria.
                  </td>
                </tr>
              )}
              {displayedItems?.map((inc) => (
                <tr key={inc.id}>
                  <td style={{ fontFamily: 'monospace', fontWeight: 700, color: 'var(--accent-cyan)' }}>
                    {getIncidentTrackingId(inc)}
                  </td>
                  <td>
                    <div style={{ fontWeight: 600, color: 'var(--text-main)' }}>
                      {inc.title || 'Emergency Call'}
                    </div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {inc.address || `${inc.latitude.toFixed(4)}, ${inc.longitude.toFixed(4)}`}
                    </div>
                  </td>
                  <td>
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      {getIncidentCategory(inc)}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                        <span
                          style={{
                            fontSize: '0.8rem',
                            fontWeight: 800,
                            color:
                              inc.operational_priority === 'CRITICAL'
                                ? '#dc2626'
                                : inc.operational_priority === 'HIGH'
                                  ? '#ea580c'
                                  : '#0284c7',
                          }}
                        >
                          {inc.operational_priority || inc.severity}
                        </span>
                        <span style={{ fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                          (Priority)
                        </span>
                      </div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                        Citizen: <span style={{ color: 'var(--text-main)' }}>{inc.severity}</span>
                      </div>
                      {inc.is_severity_discrepancy ? (
                        <span
                          title={`Citizen: ${inc.severity} vs AI Suggestion: ${inc.ai_suggested_severity || 'PENDING'}`}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '3px',
                            fontSize: '0.65rem',
                            fontWeight: 700,
                            padding: '1px 5px',
                            borderRadius: '4px',
                            background: '#fee2e2',
                            color: '#b91c1c',
                            border: '1px solid #fca5a5',
                            width: 'fit-content',
                          }}
                        >
                          <AlertTriangle size={10} />
                          <span>AI: {inc.ai_suggested_severity || 'ALERT'}</span>
                        </span>
                      ) : inc.ai_suggested_severity ? (
                        <span
                          style={{
                            fontSize: '0.68rem',
                            color: 'var(--accent-cyan)',
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '3px',
                          }}
                        >
                          <Sparkles size={9} />
                          <span>AI: {inc.ai_suggested_severity}</span>
                        </span>
                      ) : null}
                    </div>
                  </td>
                  <td>
                    <StatusBadge status={inc.status} isSos={inc.is_sos} />
                  </td>
                  <td>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      {inc.reporter_name || 'Anonymous'}
                    </div>
                  </td>
                  <td>
                    <span style={{ fontSize: '0.8rem', color: inc.assigned_volunteers_count > 0 ? 'var(--accent-emerald)' : 'var(--text-dim)', fontWeight: 600 }}>
                      {inc.assigned_volunteers_count} unit(s)
                    </span>
                  </td>
                  <td style={{ fontSize: '0.75rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                    {new Date(inc.created_at).toLocaleString([], {
                      month: 'short',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    <button
                      onClick={() => onInspectIncident(inc.id)}
                      className="btn btn-primary btn-sm"
                      id={`btn-incident-inspect-${inc.id}`}
                    >
                      <Eye size={14} />
                      <span>Dispatch / Inspect</span>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {data && data.total_pages > 1 && (
          <div
            style={{
              padding: '1rem 1.5rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              borderTop: '1px solid var(--border-subtle)',
            }}
          >
            <span style={{ fontSize: '0.85rem', color: 'var(--text-dim)' }}>
              Showing {data.items.length} of {data.total} records &bull; Page {data.page} of {data.total_pages}
            </span>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                className="btn btn-secondary btn-sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft size={16} />
                <span>Previous</span>
              </button>
              <button
                className="btn btn-secondary btn-sm"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                <span>Next</span>
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
