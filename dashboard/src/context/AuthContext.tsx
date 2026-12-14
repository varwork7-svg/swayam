import React, { createContext, useContext, useEffect, useState } from 'react'
import { apiService } from '../services/api'
import type { CurrentAdminUser } from '../types/admin'

interface AuthContextType {
  user: CurrentAdminUser | null
  token: string | null
  isLoading: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('swayam_admin_token'))
  const [user, setUser] = useState<CurrentAdminUser | null>(() => {
    const saved = localStorage.getItem('swayam_admin_user')
    return saved ? JSON.parse(saved) : null
  })
  const [isLoading, setIsLoading] = useState<boolean>(true)

  useEffect(() => {
    const verifyAuth = async () => {
      const storedToken = localStorage.getItem('swayam_admin_token')
      if (storedToken) {
        try {
          const profile = await apiService.getMe()
          if (profile.role === 'ADMIN' && profile.is_active) {
            setUser(profile)
            localStorage.setItem('swayam_admin_user', JSON.stringify(profile))
          } else {
            logout()
          }
        } catch {
          logout()
        }
      }
      setIsLoading(false)
    }

    verifyAuth()

    const handleUnauthorized = () => {
      logout()
    }
    window.addEventListener('swayam_admin_unauthorized', handleUnauthorized)
    return () => window.removeEventListener('swayam_admin_unauthorized', handleUnauthorized)
  }, [])

  const login = async (username: string, password: string) => {
    const { access_token, user: adminUser } = await apiService.login(username, password)
    localStorage.setItem('swayam_admin_token', access_token)
    localStorage.setItem('swayam_admin_user', JSON.stringify(adminUser))
    setToken(access_token)
    setUser(adminUser)
  }

  const logout = () => {
    localStorage.removeItem('swayam_admin_token')
    localStorage.removeItem('swayam_admin_user')
    setToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, token, isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
