import React, { useState } from 'react'
import {
  AlertOctagon,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Clock,
  Layers,
  PieChart,
  Radio,
  RefreshCw,
  TrendingUp,
  Zap,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { apiService } from '../services/api'
import type { AdminIncidentStats, DailyTrendPoint } from '../types/admin'

export const AnalyticsView: React.FC = () => {
  // Navigation & Time Window
  const [viewMode, setViewMode] = useState<'rolling' | 'month'>('rolling')
  const [days, setDays] = useState<number>(30)
  const [monthOffset, setMonthOffset] = useState<number>(0)
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null)
  const [touchStartX, setTouchStartX] = useState<number | null>(null)

  const queryParams =
    viewMode === 'rolling'
      ? { days }
      : { month_offset: monthOffset }

  const { data, isLoading, isFetching, refetch } = useQuery<AdminIncidentStats>({
    queryKey: ['admin_incident_stats', viewMode, days, monthOffset],
    queryFn: () => apiService.getIncidentStats(queryParams),
    refetchInterval: 30000,
  })

  // Format latency in human readable form
  const formatDuration = (seconds: number | null): string => {
    if (seconds === null || seconds === undefined) return 'N/A'
    if (seconds < 60) return `${Math.round(seconds)} sec`
    if (seconds < 3600) {
      const mins = Math.floor(seconds / 60)
      const remSec = Math.round(seconds % 60)
      return `${mins}m ${remSec}s`
    }
    const hrs = Math.floor(seconds / 3600)
    const mins = Math.floor((seconds % 3600) / 60)
    return `${hrs}h ${mins}m`
  }

  // Touch gesture handlers for mobile swipe
  const handleTouchStart = (e: React.TouchEvent) => {
    setTouchStartX(e.touches[0].clientX)
  }

  const handleTouchEnd = (e: React.TouchEvent) => {
    if (touchStartX === null) return
    const diffX = e.changedTouches[0].clientX - touchStartX
    if (diffX > 60) {
      // Swiped right -> go to previous month
      setViewMode('month')
      setMonthOffset((prev) => prev - 1)
    } else if (diffX < -60) {
      // Swiped left -> go to next month (up to current)
      setViewMode('month')
      setMonthOffset((prev) => Math.min(0, prev + 1))
    }
    setTouchStartX(null)
  }

  const typeItems: { category: string; count: number }[] = Array.isArray(data?.type_distribution)
    ? data.type_distribution
    : Object.entries(data?.type_distribution || {}).map(([category, count]) => ({
        category,
        count: Number(count),
      }))

  const severityItems: { category: string; count: number }[] = Array.isArray(
    data?.severity_distribution
  )
    ? data.severity_distribution
    : Object.entries(data?.severity_distribution || {}).map(([category, count]) => ({
        category,
        count: Number(count),
      }))

  const totalPeriod = data?.total_incidents_period ?? typeItems.reduce((acc, x) => acc + x.count, 0)
  const totalSos = data?.total_sos_period ?? data?.daily_trends?.reduce((acc, d) => acc + (d.sos || 0), 0) ?? 0

  // Calculate highest peak for Y-axis scaling (minimum of 4 so empty/low charts look balanced)
  const maxTrend = Math.max(
    ...(data?.daily_trends?.map((d) => d.total ?? 0) || [0]),
    4
  )

  const activeHoveredPoint: DailyTrendPoint | null =
    hoveredIndex !== null && data?.daily_trends && data.daily_trends[hoveredIndex]
      ? data.daily_trends[hoveredIndex]
      : null

  return (
    <div>
      {/* Header */}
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
            Response Telemetry & Analytics
          </h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            System-wide incident frequency, SOS dispatch alarms, and responder latency metrics.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          {/* View Mode & Preset Selector */}
          <div
            style={{
              display: 'flex',
              background: '#f1f5f9',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)',
              padding: '0.2rem',
              gap: '2px',
            }}
          >
            <button
              onClick={() => {
                setViewMode('rolling')
                setDays(30)
                setMonthOffset(0)
              }}
              style={{
                padding: '0.35rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                background: viewMode === 'rolling' && days === 30 ? 'var(--primary)' : 'transparent',
                color: viewMode === 'rolling' && days === 30 ? '#ffffff' : 'var(--text-muted)',
                fontSize: '0.8rem',
                fontWeight: 600,
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              Last 30 Days
            </button>
            <button
              onClick={() => {
                setViewMode('month')
                setMonthOffset(0)
              }}
              style={{
                padding: '0.35rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                background: viewMode === 'month' && monthOffset === 0 ? 'var(--primary)' : 'transparent',
                color: viewMode === 'month' && monthOffset === 0 ? '#ffffff' : 'var(--text-muted)',
                fontSize: '0.8rem',
                fontWeight: 600,
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              This Month
            </button>
            <button
              onClick={() => {
                setViewMode('month')
                setMonthOffset(-1)
              }}
              style={{
                padding: '0.35rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                background: viewMode === 'month' && monthOffset === -1 ? 'var(--primary)' : 'transparent',
                color: viewMode === 'month' && monthOffset === -1 ? '#ffffff' : 'var(--text-muted)',
                fontSize: '0.8rem',
                fontWeight: 600,
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              Last Month
            </button>
          </div>

          <button
            onClick={() => refetch()}
            className="btn btn-secondary btn-sm"
            disabled={isFetching}
            title="Refresh analytics data"
          >
            <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
            <span>Sync</span>
          </button>
        </div>
      </div>

      {/* Latency & Velocity KPI Cards */}
      <div className="stats-grid" style={{ marginBottom: '1.75rem' }}>
        {/* Incident Volume */}
        <div className="glass-card stat-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Total Logged Incidents</span>
            <Calendar size={18} color="var(--primary)" />
          </div>
          <div className="stat-value">{isLoading ? '...' : totalPeriod}</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Recorded in {data?.period_label || 'selected window'}
          </span>
        </div>

        {/* SOS Emergency Triggers */}
        <div className="glass-card stat-card crimson">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">SOS Emergency Alarms</span>
            <AlertOctagon size={18} color="#dc2626" />
          </div>
          <div className="stat-value" style={{ color: '#dc2626' }}>
            {isLoading ? '...' : totalSos}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Critical citizen-triggered SOS calls
          </span>
        </div>

        {/* Avg Assignment Time */}
        <div className="glass-card stat-card emerald">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Avg Dispatch Latency</span>
            <Clock size={18} color="var(--accent-emerald)" />
          </div>
          <div className="stat-value" style={{ color: '#059669' }}>
            {isLoading ? '...' : formatDuration(data?.avg_assignment_time_seconds ?? null)}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Initial dispatcher-to-volunteer latency
          </span>
        </div>

        {/* Avg Resolution Time */}
        <div className="glass-card stat-card amber">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Avg Resolution Latency</span>
            <Zap size={18} color="var(--accent-amber)" />
          </div>
          <div className="stat-value" style={{ color: '#d97706' }}>
            {isLoading ? '...' : formatDuration(data?.avg_resolution_time_seconds ?? null)}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Average call-to-resolved duration
          </span>
        </div>
      </div>

      {/* Daily Incident Frequency Chart (with Red SOS / Orange Standard stacked bars & Month swipe) */}
      <div
        className="glass-card"
        style={{ marginBottom: '1.75rem', padding: '1.5rem', position: 'relative' }}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
      >
        {/* Chart Header Bar: Title, Month Navigation Buttons, and Color Legend */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '1rem',
            marginBottom: '1.25rem',
            paddingBottom: '1rem',
            borderBottom: '1px solid var(--border-subtle)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div
              style={{
                width: '32px',
                height: '32px',
                borderRadius: '8px',
                background: 'rgba(234, 88, 12, 0.1)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--primary)',
              }}
            >
              <TrendingUp size={18} />
            </div>
            <div>
              <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-main)', lineHeight: 1.2 }}>
                Daily Incident Reports & SOS Breakdown
              </h3>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                {data?.period_label || 'Current Period'} &bull; Swipe horizontally or use chevrons to navigate months
              </span>
            </div>
          </div>

          {/* Month Navigation Chevrons & Legend */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem', flexWrap: 'wrap' }}>
            {/* Color Legend */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', fontSize: '0.78rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <span
                  style={{
                    width: '12px',
                    height: '12px',
                    borderRadius: '3px',
                    background: '#dc2626',
                    display: 'inline-block',
                  }}
                />
                <span style={{ fontWeight: 600, color: 'var(--text-main)' }}>SOS Alert (Red)</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <span
                  style={{
                    width: '12px',
                    height: '12px',
                    borderRadius: '3px',
                    background: 'var(--primary)',
                    display: 'inline-block',
                  }}
                />
                <span style={{ fontWeight: 600, color: 'var(--text-main)' }}>Standard Incident (Orange)</span>
              </div>
            </div>

            {/* Previous / Next Month Navigator */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                background: '#f1f5f9',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border-subtle)',
              }}
            >
              <button
                onClick={() => {
                  setViewMode('month')
                  setMonthOffset((prev) => prev - 1)
                }}
                className="btn btn-sm"
                style={{
                  background: 'transparent',
                  border: 'none',
                  padding: '0.35rem 0.6rem',
                  color: 'var(--text-main)',
                }}
                title="View previous month"
              >
                <ChevronLeft size={16} />
                <span style={{ fontSize: '0.75rem' }}>Prev Month</span>
              </button>

              <div
                style={{
                  padding: '0 0.5rem',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  color: 'var(--primary)',
                  borderLeft: '1px solid var(--border-subtle)',
                  borderRight: '1px solid var(--border-subtle)',
                  whiteSpace: 'nowrap',
                }}
              >
                {data?.period_label || 'Current Month'}
              </div>

              <button
                onClick={() => {
                  setViewMode('month')
                  setMonthOffset((prev) => Math.min(0, prev + 1))
                }}
                disabled={viewMode === 'month' && monthOffset >= 0}
                className="btn btn-sm"
                style={{
                  background: 'transparent',
                  border: 'none',
                  padding: '0.35rem 0.6rem',
                  color: viewMode === 'month' && monthOffset >= 0 ? 'var(--text-dim)' : 'var(--text-main)',
                }}
                title="View next month"
              >
                <span style={{ fontSize: '0.75rem' }}>Next Month</span>
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        </div>

        {/* Hover / Inspection Telemetry Banner */}
        <div
          style={{
            minHeight: '44px',
            background: activeHoveredPoint ? '#f8fafc' : '#fcfdfe',
            border: `1px solid ${activeHoveredPoint ? 'var(--primary)' : 'var(--border-subtle)'}`,
            borderRadius: 'var(--radius-md)',
            padding: '0.5rem 1rem',
            marginBottom: '1.25rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.75rem',
            transition: 'all 0.15s ease',
          }}
        >
          {activeHoveredPoint ? (
            <>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Calendar size={15} color="var(--primary)" />
                <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-main)' }}>
                  {activeHoveredPoint.date} ({activeHoveredPoint.day_label || 'Day Report'})
                </span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem', fontSize: '0.8rem' }}>
                <div>
                  Total Logged:{' '}
                  <strong style={{ color: 'var(--text-main)', fontSize: '0.9rem' }}>
                    {activeHoveredPoint.total}
                  </strong>
                </div>
                <div>
                  SOS Alarms:{' '}
                  <strong style={{ color: '#dc2626', fontSize: '0.9rem' }}>
                    {activeHoveredPoint.sos}
                  </strong>
                </div>
                <div>
                  Standard Reports:{' '}
                  <strong style={{ color: 'var(--primary)', fontSize: '0.9rem' }}>
                    {activeHoveredPoint.regular}
                  </strong>
                </div>
                <div>
                  Resolved:{' '}
                  <strong style={{ color: '#059669', fontSize: '0.9rem' }}>
                    {activeHoveredPoint.resolved}
                  </strong>
                </div>
              </div>
            </>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
              <Radio size={14} color="var(--primary)" />
              <span>
                Showing <strong>{data?.daily_trends?.length || 0} consecutive days</strong> for {data?.period_label || 'the current period'}. Hover over or tap any daily column to inspect exact SOS & incident volume.
              </span>
            </div>
          )}
        </div>

        {/* Chart Drawing Area */}
        {isLoading ? (
          <div style={{ textAlign: 'center', padding: '4rem 1rem', color: 'var(--text-dim)' }}>
            <span className="radar-pulse" style={{ width: '16px', height: '16px', marginBottom: '0.5rem' }} />
            <div style={{ fontSize: '0.85rem' }}>Generating incident ledger timeline...</div>
          </div>
        ) : !data?.daily_trends || data.daily_trends.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '4rem 1rem', color: 'var(--text-dim)' }}>
            No incident timeline data recorded for {data?.period_label || 'this period'}.
          </div>
        ) : (
          <div style={{ width: '100%', overflowX: 'auto', paddingBottom: '0.5rem' }}>
            <div
              style={{
                minWidth: `${data.daily_trends.length * 28}px`,
                height: '240px',
                display: 'flex',
                alignItems: 'flex-end',
                gap: '4px',
                paddingTop: '25px',
                paddingBottom: '26px',
                borderBottom: '2px solid var(--border-subtle)',
                position: 'relative',
              }}
            >
              {/* Reference Gridlines */}
              <div
                style={{
                  position: 'absolute',
                  left: 0,
                  right: 0,
                  top: '25px',
                  borderTop: '1px dashed #e2e8f0',
                  pointerEvents: 'none',
                }}
              />
              <div
                style={{
                  position: 'absolute',
                  left: 0,
                  right: 0,
                  top: '50%',
                  borderTop: '1px dashed #e2e8f0',
                  pointerEvents: 'none',
                }}
              />

              {/* Day Columns */}
              {data.daily_trends.map((pt, idx) => {
                const total = pt.total || 0
                const sos = pt.sos || 0
                const regular = pt.regular ?? Math.max(0, total - sos)

                // Total height scaling based on period peak
                const totalHeightPx = total > 0 ? Math.max(18, Math.round((total / maxTrend) * 160)) : 3

                // Split percentage between SOS (Red) and Regular (Amber)
                const sosPercent = total > 0 ? (sos / total) * 100 : 0
                const regularPercent = 100 - sosPercent

                const isHovered = hoveredIndex === idx
                const dayNumber = pt.date.split('-')[2] || `${idx + 1}`

                return (
                  <div
                    key={pt.date || idx}
                    onMouseEnter={() => setHoveredIndex(idx)}
                    onMouseLeave={() => setHoveredIndex(null)}
                    onClick={() => setHoveredIndex(idx)}
                    style={{
                      flex: 1,
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'flex-end',
                      cursor: 'pointer',
                      borderRadius: '4px',
                      background: isHovered ? 'rgba(234, 88, 12, 0.08)' : 'transparent',
                      padding: '0 2px',
                      transition: 'background 0.15s ease',
                      position: 'relative',
                    }}
                    title={`${pt.date}: ${total} incident(s) (${sos} SOS, ${regular} regular)`}
                  >
                    {/* Top Count Callout */}
                    {total > 0 && (
                      <span
                        style={{
                          fontSize: '0.68rem',
                          fontWeight: 700,
                          color: sos > 0 ? '#dc2626' : 'var(--text-main)',
                          marginBottom: '4px',
                          lineHeight: 1,
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {total}
                      </span>
                    )}

                    {/* Stacked Bar Container */}
                    <div
                      style={{
                        width: '100%',
                        maxWidth: '24px',
                        height: `${totalHeightPx}px`,
                        borderRadius: total > 0 ? '4px 4px 0 0' : '2px',
                        overflow: 'hidden',
                        display: 'flex',
                        flexDirection: 'column',
                        justifyContent: 'flex-end',
                        background: total === 0 ? '#cbd5e1' : 'transparent',
                        boxShadow: isHovered ? '0 0 10px rgba(234, 88, 12, 0.35)' : 'none',
                        transition: 'all 0.2s cubic-bezier(0.16, 1, 0.3, 1)',
                      }}
                    >
                      {total > 0 && (
                        <>
                          {/* Top Segment: Red SOS Emergency Reports */}
                          {sos > 0 && (
                            <div
                              style={{
                                width: '100%',
                                height: `${sosPercent}%`,
                                background: '#dc2626',
                                transition: 'height 0.3s ease',
                              }}
                              title={`${sos} SOS emergency report(s)`}
                            />
                          )}

                          {/* Bottom Segment: Orange/Amber Standard Reports */}
                          {regular > 0 && (
                            <div
                              style={{
                                width: '100%',
                                height: `${regularPercent}%`,
                                background: 'linear-gradient(180deg, #f97316, var(--primary))',
                                transition: 'height 0.3s ease',
                              }}
                              title={`${regular} standard incident report(s)`}
                            />
                          )}
                        </>
                      )}
                    </div>

                    {/* X-Axis Day Number Label */}
                    <span
                      style={{
                        position: 'absolute',
                        bottom: '-22px',
                        fontSize: '0.65rem',
                        fontFamily: 'monospace',
                        fontWeight: isHovered || Number(dayNumber) % 5 === 0 ? 700 : 500,
                        color: isHovered ? 'var(--primary)' : 'var(--text-dim)',
                      }}
                    >
                      {dayNumber}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </div>

      {/* Distributions Side-by-Side Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
        {/* Category Breakdown */}
        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '1.25rem' }}>
            <Layers size={18} color="var(--accent-cyan)" />
            <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--text-main)' }}>
              Incident Category Distribution
            </h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            {typeItems.length === 0 ? (
              <div style={{ color: 'var(--text-dim)', fontSize: '0.85rem', padding: '1rem 0' }}>
                No categorical incidents recorded in this timeframe.
              </div>
            ) : (
              typeItems.map((item) => {
                const total = totalPeriod || 1
                const pct = Math.round((item.count / total) * 100)
                return (
                  <div key={item.category}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        fontSize: '0.85rem',
                        marginBottom: '4px',
                      }}
                    >
                      <span style={{ color: 'var(--text-main)', fontWeight: 500 }}>{item.category}</span>
                      <span style={{ color: 'var(--text-muted)' }}>
                        {item.count} ({pct}%)
                      </span>
                    </div>
                    <div
                      style={{
                        height: '8px',
                        background: '#f1f5f9',
                        borderRadius: '4px',
                        overflow: 'hidden',
                      }}
                    >
                      <div
                        style={{
                          width: `${pct}%`,
                          height: '100%',
                          background: 'linear-gradient(90deg, var(--accent-cyan), var(--primary))',
                          borderRadius: '4px',
                        }}
                      />
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>

        {/* Severity Breakdown */}
        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '1.25rem' }}>
            <PieChart size={18} color="var(--accent-crimson)" />
            <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--text-main)' }}>
              Severity Classification Breakdown
            </h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            {severityItems.length === 0 ? (
              <div style={{ color: 'var(--text-dim)', fontSize: '0.85rem', padding: '1rem 0' }}>
                No severity records logged in this timeframe.
              </div>
            ) : (
              severityItems.map((item) => {
                const total = totalPeriod || 1
                const pct = Math.round((item.count / total) * 100)
                const color =
                  item.category === 'CRITICAL'
                    ? '#dc2626'
                    : item.category === 'HIGH'
                    ? '#ea580c'
                    : 'var(--primary)'
                return (
                  <div key={item.category}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        fontSize: '0.85rem',
                        marginBottom: '4px',
                      }}
                    >
                      <span style={{ color: 'var(--text-main)', fontWeight: 500 }}>{item.category}</span>
                      <span style={{ color: 'var(--text-muted)' }}>
                        {item.count} ({pct}%)
                      </span>
                    </div>
                    <div
                      style={{
                        height: '8px',
                        background: '#f1f5f9',
                        borderRadius: '4px',
                        overflow: 'hidden',
                      }}
                    >
                      <div
                        style={{
                          width: `${pct}%`,
                          height: '100%',
                          background: color,
                          borderRadius: '4px',
                        }}
                      />
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
