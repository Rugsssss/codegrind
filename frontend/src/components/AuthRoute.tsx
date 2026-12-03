import { useEffect, useState } from 'react'
import { Navigate, Outlet } from 'react-router-dom'
import { getMe } from '../lib/api'
import { PresenceProvider } from './Presence'

export default function AuthRoute({ guestOnly = false }: { guestOnly?: boolean }) {
  const [loggedIn, setLoggedIn] = useState<boolean | null>(null)

  useEffect(() => {
    getMe()
      .then(() => setLoggedIn(true))
      .catch(() => setLoggedIn(false))
  }, [])

  if (loggedIn === null) return null

  if (guestOnly) return loggedIn ? <Navigate to="/dashboard" replace /> : <Outlet />

  // Logged-in pages share one presence WebSocket (friends' live online status).
  return loggedIn ? (
    <PresenceProvider>
      <Outlet />
    </PresenceProvider>
  ) : (
    <Navigate to="/login" replace />
  )
}
