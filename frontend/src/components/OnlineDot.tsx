import { timeAgo } from '@/utils/timeAgo'
import { usePresence } from './Presence'

/** Live online indicator for a friend / group member (WebSocket-driven).
 *  `showOffline` also renders a grey dot + "last seen" for offline users. */
export default function OnlineDot({
  userId,
  fallback,
  showOffline = false,
}: {
  userId: number
  fallback?: { is_online?: boolean; last_seen?: string | null }
  showOffline?: boolean
}) {
  const { online, lastSeen } = usePresence(userId, fallback)

  if (online) {
    return (
      <span className="relative inline-flex h-2 w-2 shrink-0" title="Online now">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#9bec00] opacity-50" />
        <span className="relative inline-flex h-2 w-2 rounded-full bg-[#9bec00]" />
        <span className="sr-only">online</span>
      </span>
    )
  }

  if (!showOffline) return null

  return (
    <span className="inline-flex shrink-0 items-center gap-1.5 text-[11px] font-normal text-[#71717a]" title="Offline">
      <span className="inline-flex h-2 w-2 rounded-full bg-[#3f3f46]" />
      {lastSeen ? `last seen ${lastSeenLabel(lastSeen)}` : 'offline'}
    </span>
  )
}

function lastSeenLabel(iso: string) {
  return Date.now() - new Date(iso).getTime() < 60_000 ? 'just now' : timeAgo(iso)
}

