import React, {
  createContext,
  useState,
  useEffect,
  useCallback,
  useMemo,
  useRef,
  type ReactNode,
} from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { authApi, type User } from 'src/features/auth/api/authApi'
import { useToast } from 'src/shared/hooks/useToast'

interface AuthContextType {
  user: User | null
  login: (username: string, password: string) => Promise<User>
  logout: () => Promise<void>
  isAuthenticated: boolean
  isLoading: boolean
  inactivityTimeout: number
  updateTimeout: (timeout: number) => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

interface AuthProviderProps {
  children: ReactNode
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [inactivityTimeout, setInactivityTimeout] = useState(300)
  const toast = useToast()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const inactivityTimerRef = useRef<number | null>(null)
  const lastActivityRef = useRef<number>(Date.now())

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      // Ignore error
    } finally {
      setUser(null)
      if (inactivityTimerRef.current) {
        clearTimeout(inactivityTimerRef.current)
      }
      // Clear react-query cache so no stale data survives the session.
      queryClient.clear()
      navigate('/login', { replace: true })
    }
  }, [navigate, queryClient])

  // Resetar timer de inatividade
  const resetInactivityTimer = useCallback(() => {
    lastActivityRef.current = Date.now()

    if (inactivityTimerRef.current) {
      clearTimeout(inactivityTimerRef.current)
    }

    inactivityTimerRef.current = setTimeout(() => {
      // Logout automático por inatividade
      toast.warning('Sessão expirada por inatividade')
      logout()
    }, inactivityTimeout * 1000)
  }, [inactivityTimeout, logout, toast])

  // Monitorar atividade do usuário
  useEffect(() => {
    if (!user) return

    const events = ['mousedown', 'keydown', 'scroll', 'touchstart']

    // `scroll` dispara dezenas de vezes por gesto, e cada chamada fazia um
    // clearTimeout + setTimeout. Reagendar o timer no máximo uma vez por
    // segundo é indistinguível para o usuário (a janela de inatividade é de
    // minutos) e elimina o churn.
    const THROTTLE_MS = 1000
    let lastReset = 0

    const handleActivity = () => {
      const now = Date.now()
      if (now - lastReset < THROTTLE_MS) return
      lastReset = now
      resetInactivityTimer()
    }

    events.forEach((event) => {
      document.addEventListener(event, handleActivity, { passive: true })
    })

    // Iniciar timer
    lastReset = Date.now()
    resetInactivityTimer()

    return () => {
      events.forEach((event) => {
        document.removeEventListener(event, handleActivity)
      })
      if (inactivityTimerRef.current) {
        clearTimeout(inactivityTimerRef.current)
      }
    }
  }, [user, resetInactivityTimer])

  // Carregar usuário ao montar (verifica cookies)
  useEffect(() => {
    const loadUser = async () => {
      try {
        const userData = await authApi.getCurrentUser()
        setUser(userData)
        setInactivityTimeout(userData.inactivity_timeout || 300)
      } catch {
        // Sem sessão ativa
      } finally {
        setIsLoading(false)
      }
    }

    loadUser()
  }, [])

  const login = useCallback(async (username: string, password: string) => {
    // Limpar flag de redirecionamento
    sessionStorage.removeItem('auth_redirect')
    const data = await authApi.login(username, password)
    setUser(data.user)
    setInactivityTimeout(data.user.inactivity_timeout || 300)
    return data.user
  }, [])

  const updateTimeout = useCallback(
    async (timeout: number) => {
      await authApi.updateTimeout(timeout)
      setInactivityTimeout(timeout)
      if (user) {
        setUser({ ...user, inactivity_timeout: timeout })
      }
    },
    [user]
  )

  const value = useMemo<AuthContextType>(
    () => ({
      user,
      login,
      logout,
      isAuthenticated: !!user,
      isLoading,
      inactivityTimeout,
      updateTimeout,
    }),
    [user, isLoading, inactivityTimeout, login, logout, updateTimeout]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => {
  const context = React.useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
