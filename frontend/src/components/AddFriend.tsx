import { useToast } from '@pxlkit/ui-kit'
import { useEffect, useState } from 'react'
import {
  getFriendRequests,
  respondToFriendRequest,
  searchUsers,
  sendFriendRequest,
  type UserSearchResult,
} from '../lib/api'

const STATUS_LABEL: Record<UserSearchResult['relationship_status'], string> = {
  NONE: 'Add friend',
  PENDING_INCOMING: 'Accept',
  PENDING_OUTGOING: 'Requested',
  FRIENDS: 'Friends',
}

/** Username search with an add / accept button per result. */
export default function AddFriend({ onChange }: { onChange?: () => void }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<UserSearchResult[]>([])
  const { toast } = useToast()
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (query.trim().length < 2) {
      setResults([])
      return
    }
    let stale = false
    searchUsers(query.trim())
      .then((r) => {
        if (stale) return
        setResults(r)
        setError(null)
      })
      .catch(() => !stale && setError("Couldn't search right now. Please try again."))
    return () => {
      stale = true
    }
  }, [query])

  async function act(user: UserSearchResult) {
    setError(null)
    const sending = user.relationship_status === 'NONE'
    try {
      if (user.relationship_status === 'NONE') {
        await sendFriendRequest(user.username)
      } else {
        const { incoming } = await getFriendRequests()
        const request = incoming.find((r) => r.sender_username === user.username)
        if (request) await respondToFriendRequest(request.id, 'accept')
      }
      setResults((rs) =>
        rs.map((r) =>
          r.id === user.id
            ? { ...r, relationship_status: r.relationship_status === 'NONE' ? 'PENDING_OUTGOING' : 'FRIENDS' }
            : r,
        ),
      )
      onChange?.()
      toast.success(sending ? 'Friend request sent' : `You're now friends with ${user.username}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    }
  }

  return (
    <div>
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="search by username..."
        className="w-full rounded-xl border border-[#27272a] bg-black px-4 py-2.5 text-sm text-white placeholder-[#71717a] focus:border-[#9bec00] focus:outline-none"
      />
      {error && <p className="mt-2 text-sm text-[#f87171]">{error}</p>}
      {query.trim().length >= 2 && results.length === 0 && (
        <p className="mt-3 text-sm text-[#71717a]">No users found.</p>
      )}
      <ul className="mt-2 divide-y divide-[#1c1c1f]">
        {results.map((user) => {
          const actionable = user.relationship_status === 'NONE' || user.relationship_status === 'PENDING_INCOMING'
          return (
            <li key={user.id} className="flex items-center justify-between gap-3 py-2.5">
              <div className="min-w-0">
                <p className="truncate font-semibold text-white" title={user.username}>
                  {user.username}
                </p>
                <p className="text-xs text-[#71717a]">{user.total_xp.toLocaleString()} XP</p>
              </div>
              <button
                disabled={!actionable}
                onClick={() => act(user)}
                className={`shrink-0 rounded-full px-4 py-1.5 text-xs font-bold whitespace-nowrap ${
                  actionable ? 'bg-[#9bec00] text-black hover:brightness-110' : 'bg-[#1c1c1f] text-[#a1a1aa]'
                }`}
              >
                {STATUS_LABEL[user.relationship_status]}
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
