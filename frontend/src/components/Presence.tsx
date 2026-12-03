import { useToast } from '@pxlkit/ui-kit'
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { DATA_CHANGED_EVENT } from '@/api'

/** Live status of one friend / group member, pushed over the WebSocket. */
export interface PresenceStatus {
  id: number
  username: string
  online: boolean
  last_seen: string | null
}

interface PresenceState {
  statuses: Map<number, PresenceStatus>
  /** True while the WebSocket is connected (shown as a LIVE badge). */
  live: boolean
}

const PresenceContext = createContext<PresenceState>({ statuses: new Map(), live: false })

const NOT_LOGGED_IN = 4401 // close code from users/consumers.py
const MAX_RETRY_MS = 15_000

/** Opens one WebSocket (ws/presence/) for every logged-in page and keeps a
 *  map of friends' online status. Reconnects with backoff if it drops. */
export function PresenceProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<PresenceState>({ statuses: new Map(), live: false })
  const statusesRef = useRef(state.statuses)
  const { toast } = useToast()
  const toastRef = useRef(toast)
  toastRef.current = toast

  useEffect(() => {
    let socket: WebSocket | null = null
    let retryMs = 1000
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    let stopped = false

    const update = (statuses: Map<number, PresenceStatus>, live: boolean) => {
      statusesRef.current = statuses
      setState({ statuses, live })
    }

    const open = () => {
      const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
      socket = new WebSocket(`${protocol}://${window.location.host}/ws/presence/`)

      socket.onopen = () => {
        retryMs = 1000
        update(statusesRef.current, true)
      }

      socket.onmessage = (event) => {
        const message = JSON.parse(event.data)
        if (message.type === 'snapshot') {
          const users = message.users as PresenceStatus[]
          update(new Map(users.map((u) => [u.id, u])), true)
        } else if (message.type === 'presence') {
          const { type: _type, ...status } = message as PresenceStatus & { type: string }
          const before = statusesRef.current.get(status.id)
          const next = new Map(statusesRef.current)
          next.set(status.id, status)
          update(next, true)
          if (status.online && !before?.online) {
            toastRef.current.info(`${status.username} is online`)
          }
        }
      }

      socket.onclose = (event) => {
        update(statusesRef.current, false)
        if (stopped || event.code === NOT_LOGGED_IN) return
        retryTimer = setTimeout(open, retryMs)
        retryMs = Math.min(retryMs * 2, MAX_RETRY_MS)
      }
    }

    // Friendships / groups can change after any action: ask for a fresh snapshot.
    const refresh = () => {
      if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'refresh' }))
    }
    window.addEventListener(DATA_CHANGED_EVENT, refresh)

    open()
    return () => {
      stopped = true
      clearTimeout(retryTimer)
      window.removeEventListener(DATA_CHANGED_EVENT, refresh)
      socket?.close()
    }
  }, [])

  return <PresenceContext.Provider value={state}>{children}</PresenceContext.Provider>
}

/** Whether the presence WebSocket is connected. */
export function usePresenceLive() {
  return useContext(PresenceContext).live
}

/** Live status for one user, falling back to what the REST API said until
 *  the socket has reported on them. */
export function usePresence(userId: number, fallback?: { is_online?: boolean; last_seen?: string | null }) {
  const status = useContext(PresenceContext).statuses.get(userId)
  return {
    online: status ? status.online : !!fallback?.is_online,
    lastSeen: status ? status.last_seen : fallback?.last_seen ?? null,
  }
}

/** Number of visible friends / group members online right now. */
export function useOnlineCount(userIds: number[]) {
  const { statuses } = useContext(PresenceContext)
  return userIds.filter((id) => statuses.get(id)?.online).length
}
