import {
  createContext,
  useContext,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import { apiFetch, clearAccessToken, setAccessToken } from './api'

export type AuthUser = {
  id: number
  username: string
  role: 'admin' | 'viewer'
  is_active: boolean
  created_at: string
}

type AuthContextValue = {
  user: AuthUser | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  authError: string | null
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [authError, setAuthError] = useState<string | null>(null)

  async function login(username: string, password: string) {
    setAuthError(null)
    const response = await fetch('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (!response.ok) {
      throw new Error('Invalid username or password.')
    }

    const body: unknown = await response.json()
    if (
      typeof body !== 'object' ||
      body === null ||
      !('access_token' in body) ||
      typeof body.access_token !== 'string'
    ) {
      throw new Error('The login response was invalid.')
    }

    setAccessToken(body.access_token)
    const profileResponse = await apiFetch('/auth/me')
    if (!profileResponse.ok) {
      clearAccessToken()
      throw new Error('Unable to load your profile.')
    }
    const profile: unknown = await profileResponse.json()
    if (
      typeof profile !== 'object' ||
      profile === null ||
      !('username' in profile) ||
      !('role' in profile)
    ) {
      clearAccessToken()
      throw new Error('The profile response was invalid.')
    }
    setUser(profile as AuthUser)
  }

  function logout() {
    clearAccessToken()
    setUser(null)
    setAuthError(null)
  }

  return (
    <AuthContext.Provider value={{ user, login, logout, authError }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}

export function LoginPage() {
  const { login, authError } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(authError)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setError(null)
    try {
      await login(username, password)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to sign in.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="login-shell">
      <section className="login-card" aria-labelledby="login-title">
        <div className="login-brand">
          <span className="brand-mark" aria-hidden="true">N</span>
          <span>NetPulse</span>
        </div>
        <h1 id="login-title">Network operations login</h1>
        <p>Sign in to monitor the protected device inventory.</p>
        <form className="login-form" onSubmit={handleSubmit}>
          <label>
            Username
            <input
              autoComplete="username"
              maxLength={100}
              onChange={(event) => setUsername(event.target.value)}
              required
              value={username}
            />
          </label>
          <label>
            Password
            <div className="password-input">
              <input
                autoComplete="current-password"
                maxLength={1024}
                onChange={(event) => setPassword(event.target.value)}
                required
                type={showPassword ? 'text' : 'password'}
                value={password}
              />
              <button
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>
          </label>
          {error && <p className="feedback-message error-message" role="alert">{error}</p>}
          <button className="primary-button" disabled={loading} type="submit">
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>
    </main>
  )
}
