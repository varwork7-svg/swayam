import axios, { AxiosError } from 'axios'
import type {
  AdminIncidentDetail,
  AdminIncidentListItem,
  AdminIncidentStats,
  AdminPagedResponse,
  AdminStatsOverview,
  AdminUserDetail,
  AdminUserListItem,
  AdminVolunteerDetail,
  AdminVolunteerListItem,
  AdminVolunteerRedispatchRequest,
  AdminVolunteerRedispatchResponse,
  CurrentAdminUser,
  IncidentSeverity,
  IncidentStatus,
  IncidentType,
  UserRole,
} from '../types/admin'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export const apiClient = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor: attach bearer token
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('swayam_admin_token')
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor: handle 401
apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('swayam_admin_token')
      localStorage.removeItem('swayam_admin_user')
      if (window.location.pathname !== '/login') {
        window.dispatchEvent(new Event('swayam_admin_unauthorized'))
      }
    }
    return Promise.reject(error)
  }
)

export const apiService = {
  // Authentication
  async login(username: string, password: string): Promise<{ access_token: string; user: CurrentAdminUser }> {
    const res = await axios.post<{ access_token: string; token_type: string }>(
      `${BASE_URL}/api/v1/auth/login`,
      { identifier: username, password },
      {
        headers: { 'Content-Type': 'application/json' },
      }
    )

    const token = res.data.access_token
    // Fetch profile to confirm ADMIN role
    const profileRes = await axios.get<CurrentAdminUser>(`${BASE_URL}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })

    if (profileRes.data.role !== 'ADMIN') {
      throw new Error('Access Denied: Administrator role is required to access the Command Center.')
    }

    if (!profileRes.data.is_active) {
      throw new Error('Account Deactivated: This administrator account is currently inactive.')
    }

    return { access_token: token, user: profileRes.data }
  },

  async getMe(): Promise<CurrentAdminUser> {
    const res = await apiClient.get<CurrentAdminUser>('/api/v1/auth/me')
    return res.data
  },

  // Stats
  async getOverviewStats(): Promise<AdminStatsOverview> {
    const res = await apiClient.get<AdminStatsOverview>('/api/v1/admin/stats/overview')
    return res.data
  },

  async getIncidentStats(params?: {
    days?: number
    month_offset?: number
    month?: number
    year?: number
  } | number): Promise<AdminIncidentStats> {
    const queryParams = typeof params === 'number' ? { days: params } : (params ?? { days: 30 })
    const res = await apiClient.get<AdminIncidentStats>('/api/v1/admin/stats/incidents', {
      params: queryParams,
    })
    return res.data
  },

  // Incidents
  async getIncidents(params?: {
    status?: IncidentStatus | string
    type?: IncidentType | string
    is_sos?: boolean
    search?: string
    page?: number
    page_size?: number
  }): Promise<AdminPagedResponse<AdminIncidentListItem>> {
    const res = await apiClient.get<AdminPagedResponse<AdminIncidentListItem>>('/api/v1/admin/incidents', {
      params,
    })
    return res.data
  },

  async getIncidentDetail(id: string): Promise<AdminIncidentDetail> {
    const res = await apiClient.get<AdminIncidentDetail>(`/api/v1/admin/incidents/${id}`)
    return res.data
  },

  async updateIncidentStatus(
    id: string,
    payload: { status: IncidentStatus; reason?: string }
  ): Promise<AdminIncidentDetail> {
    const res = await apiClient.patch<AdminIncidentDetail>(`/api/v1/admin/incidents/${id}/status`, payload)
    return res.data
  },

  async overrideIncidentPriority(
    id: string,
    payload: { operational_priority: IncidentSeverity; reason: string }
  ): Promise<AdminIncidentDetail> {
    const res = await apiClient.patch<AdminIncidentDetail>(`/api/v1/admin/incidents/${id}/priority`, payload)
    return res.data
  },

  async assignVolunteer(
    incidentId: string,
    payload: { volunteer_id: string; notes?: string; reason?: string }
  ): Promise<AdminIncidentDetail> {
    const res = await apiClient.post<AdminIncidentDetail>(`/api/v1/admin/incidents/${incidentId}/assign`, payload)
    return res.data
  },

  async redispatchVolunteers(
    incidentId: string,
    payload: AdminVolunteerRedispatchRequest
  ): Promise<AdminVolunteerRedispatchResponse> {
    const res = await apiClient.post<AdminVolunteerRedispatchResponse>(
      `/api/v1/admin/incidents/${incidentId}/redispatch-volunteers`,
      payload
    )
    return res.data
  },

  // Users
  async getUsers(params?: {
    role?: UserRole | string
    is_active?: boolean
    search?: string
    page?: number
    page_size?: number
  }): Promise<AdminPagedResponse<AdminUserListItem>> {
    const res = await apiClient.get<AdminPagedResponse<AdminUserListItem>>('/api/v1/admin/users', {
      params,
    })
    return res.data
  },

  async getUserDetail(id: string): Promise<AdminUserDetail> {
    const res = await apiClient.get<AdminUserDetail>(`/api/v1/admin/users/${id}`)
    return res.data
  },

  async updateUserStatus(
    id: string,
    payload: { is_active: boolean; reason?: string }
  ): Promise<AdminUserDetail> {
    const res = await apiClient.patch<AdminUserDetail>(`/api/v1/admin/users/${id}/status`, payload)
    return res.data
  },

  // Volunteers
  async getVolunteers(params?: {
    is_available?: boolean
    search?: string
    page?: number
    page_size?: number
  }): Promise<AdminPagedResponse<AdminVolunteerListItem>> {
    const res = await apiClient.get<AdminPagedResponse<AdminVolunteerListItem>>('/api/v1/admin/volunteers', {
      params,
    })
    return res.data
  },

  async getVolunteerDetail(id: string): Promise<AdminVolunteerDetail> {
    const res = await apiClient.get<AdminVolunteerDetail>(`/api/v1/admin/volunteers/${id}`)
    return res.data
  },

  async updateVolunteerAvailability(
    id: string,
    payload: { is_available: boolean; reason?: string }
  ): Promise<AdminVolunteerDetail> {
    const res = await apiClient.patch<AdminVolunteerDetail>(
      `/api/v1/admin/volunteers/${id}/availability`,
      payload
    )
    return res.data
  },
}
