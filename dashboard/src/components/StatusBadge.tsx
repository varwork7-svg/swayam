import React from 'react'

interface StatusBadgeProps {
  status: string
  isSos?: boolean
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, isSos }) => {
  if (isSos) {
    return (
      <span className="badge badge-sos" id={`badge-sos-${status.toLowerCase()}`}>
        <span className="badge-dot" />
        SOS • {status}
      </span>
    )
  }

  const s = status.toUpperCase()
  let badgeClass = 'badge-pending'
  if (s === 'ASSIGNED') badgeClass = 'badge-assigned'
  else if (s === 'IN_PROGRESS') badgeClass = 'badge-in-progress'
  else if (s === 'RESOLVED' || s === 'ACTIVE' || s === 'COMPLETED' || s === 'AVAILABLE') badgeClass = 'badge-resolved'
  else if (s === 'CANCELLED' || s === 'INACTIVE' || s === 'BUSY' || s === 'DECLINED') badgeClass = 'badge-cancelled'

  return (
    <span className={`badge ${badgeClass}`} id={`badge-status-${status.toLowerCase()}`}>
      <span className="badge-dot" />
      {status.replace('_', ' ')}
    </span>
  )
}
