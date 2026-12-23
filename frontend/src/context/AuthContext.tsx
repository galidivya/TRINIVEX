import React, { createContext, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from '../api'
import type { User } from '../types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (payload: { name: string; email: string; password: string; role: 'student' | 'teacher'; grade_level?: string; educator_invite?: string }) => Promise<User>
  demoLogin: (role: 'student' | 'teacher') => Promise<User>
  completeOnboarding: (payload: { grade_level: string; learning_goal: string; preferred_difficulty: string }) => Promise<User>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState<boolean>(true)

  const refreshUser = async () => {
    const token = getToken()
    if (!token) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const data = await api.me()
      setUser(data.user)
    } catch {
      setToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshUser()
  }, [])

  const login = async (email: string, password: string) => {
    const data = await api.login({ email, password })
    setToken(data.token)
    setUser(data.user)
    return data.user as User
  }

  const register = async (payload: { name: string; email: string; password: string; role: 'student' | 'teacher'; grade_level?: string; educator_invite?: string }) => {
    const data = await api.register(payload)
    setToken(data.token)
    setUser(data.user)
    return data.user as User
  }

  const demoLogin = async (role: 'student' | 'teacher') => {
    const data = await api.demoLogin(role)
    setToken(data.token)
    setUser(data.user)
    return data.user as User
  }

  const completeOnboarding = async (payload: { grade_level: string; learning_goal: string; preferred_difficulty: string }) => {
    const data = await api.onboard(payload)
    setUser(data.user)
    return data.user as User
  }

  const logout = async () => {
    try {
      await api.logout()
    } catch {
      // ignore
    }
    setToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, demoLogin, completeOnboarding, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
