import { useCallback, useEffect, useState } from 'react'
import {
  createGroup,
  getFriendRequests,
  getFriends,
  getGroup,
  getMe,
  setShowOnline,
  inviteToGroup,
  leaveGroup,
  removeFriend,
  respondToFriendRequest,
  respondToGroupInvite,
  type FriendRequest,
  type GroupState,
  type SocialUser,
} from '../lib/api'
import { useToast } from '@pxlkit/ui-kit'
import AddFriend from './AddFriend'
import OnlineDot from './OnlineDot'
import { useOnlineCount, usePresenceLive } from './Presence'
import GroupGoals from './GroupGoals'
import { CARD, LABEL } from './animations'

const BUTTON = 'rounded-full px-4 py-1.5 text-xs font-bold'
const PRIMARY = `${BUTTON} bg-[#9bec00] text-black hover:brightness-110 disabled:opacity-50`
const SECONDARY = `${BUTTON} bg-[#1c1c1f] text-white hover:bg-[#27272a]`
const DANGER = `${BUTTON} bg-[#1c1c1f] text-[#f87171] hover:bg-[#27272a]`

/** Profile section: your group (room of 4), friend list, requests, add friend. */
export default function FriendsAndGroup() {
  const [friends, setFriends] = useState<SocialUser[]>([])
  const [requests, setRequests] = useState<{ incoming: FriendRequest[]; outgoing: FriendRequest[] }>({
    incoming: [],
    outgoing: [],
  })
  const [groupState, setGroupState] = useState<GroupState>({ group: null, invites: [] })
  const [groupName, setGroupName] = useState('')
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(() => {
    Promise.all([getFriends(), getFriendRequests(), getGroup()])
      .then(([f, r, g]) => {
        setFriends(f)
        setRequests(r)
        setGroupState(g)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load friends'))
  }, [])

  useEffect(() => {
    refresh()
    // Keep friends' online dots current while the page is open.
    const timer = setInterval(refresh, 60_000)
    return () => clearInterval(timer)
  }, [refresh])

  // "Appear online" privacy toggle (null until loaded).
  const [showOnline, setShowOnlineState] = useState<boolean | null>(null)
  useEffect(() => {
    getMe()
      .then((me) => setShowOnlineState(me.show_online))
      .catch(() => setShowOnlineState(null))
  }, [])

  async function toggleShowOnline() {
    if (showOnline === null) return
    const next = !showOnline
    setShowOnlineState(next) // optimistic
    try {
      await setShowOnline(next)
      toast.success(next ? 'Friends can see when you are online' : 'You now appear offline')
    } catch (err) {
      setShowOnlineState(!next)
      setError(err instanceof Error ? err.message : "Couldn't update your online status")
    }
  }

  const onlineCount = useOnlineCount(friends.map((f) => f.id))
  const live = usePresenceLive()

  const { toast } = useToast()

  // Runs an action, toasts on success or surfaces its error, then reloads everything.
  async function run(action: () => Promise<unknown>, success?: string) {
    setError(null)
    try {
      await action()
      if (success) toast.success(success)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    }
    refresh()
  }

  const { group, invites } = groupState
  const memberIds = new Set(group?.members.map((m) => m.id))
  const seatsLeft = group ? group.max_members - group.members.length : 0

  return (
    <div className="mt-6 space-y-6 text-[#f4f4f5]">
      <h2 className="text-2xl font-bold">friends & group.</h2>
      {error && <p className="text-sm text-[#f87171]">{error}</p>}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className={CARD}>
          <p className={LABEL}>Your group</p>
          {group ? (
            <>
              <div className="mt-3 flex items-center justify-between gap-4">
                <h3 className="text-xl font-extrabold text-white">{group.name}</h3>
                <span className="text-xs text-[#a1a1aa]">
                  {group.members.length} / {group.max_members} seats
                </span>
              </div>
              <ul className="mt-3 divide-y divide-[#1c1c1f]">
                {group.members.map((m) => (
                  <li key={m.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="truncate font-semibold text-white" title={m.username}>
                        {m.username}
                      </span>
                      <OnlineDot userId={m.id} fallback={m} />
                    </span>
                    <span className={`shrink-0 whitespace-nowrap ${m.status === 'ACTIVE' ? 'text-[#a1a1aa]' : 'text-[#facc15]'}`}>
                      {m.status === 'ACTIVE' ? `${m.total_xp.toLocaleString()} XP` : 'invited'}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-[#71717a]">
                {seatsLeft > 0
                  ? `${seatsLeft} seat${seatsLeft === 1 ? '' : 's'} left — invite friends from your friend list.`
                  : 'Your group is full.'}
              </p>
              <GroupGoals />
              <button className={`${DANGER} mt-4`} onClick={() => run(leaveGroup, 'Left the group')}>
                Leave group
              </button>
            </>
          ) : (
            <>
              <p className="mt-3 text-sm text-[#a1a1aa]">
                Groups are rooms of up to 4 friends. Your leaderboard and group activity are shared with them.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                <input
                  value={groupName}
                  onChange={(e) => setGroupName(e.target.value)}
                  placeholder="group name (optional)"
                  maxLength={60}
                  className="min-w-0 flex-1 rounded-xl border border-[#27272a] bg-black px-4 py-2 text-sm text-white placeholder-[#71717a] focus:border-[#9bec00] focus:outline-none"
                />
                <button className={PRIMARY} onClick={() => run(() => createGroup(groupName.trim()), 'Group created')}>
                  Create group
                </button>
              </div>
            </>
          )}

          {invites.length > 0 && (
            <div className="mt-6">
              <p className={LABEL}>Group invites</p>
              <ul className="mt-2 divide-y divide-[#1c1c1f]">
                {invites.map((invite) => (
                  <li key={invite.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                    <span className="text-white">
                      <span className="font-semibold">{invite.group.name}</span>
                      <span className="text-[#71717a]"> · from {invite.invited_by ?? 'someone'}</span>
                    </span>
                    <span className="flex shrink-0 flex-wrap justify-end gap-2">
                      <button className={PRIMARY} onClick={() => run(() => respondToGroupInvite(invite.id, 'accept'), `Joined ${invite.group.name}`)}>
                        Join
                      </button>
                      <button className={SECONDARY} onClick={() => run(() => respondToGroupInvite(invite.id, 'decline'), 'Invite declined')}>
                        Decline
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <div className="flex flex-col gap-6">
        <section className={`${CARD} flex flex-1 flex-col`}>
          <div className="flex items-center justify-between gap-3">
            <p className={LABEL}>
              Friends ({friends.length})
              {onlineCount > 0 && <span className="ml-2 normal-case text-[#9bec00]">{onlineCount} online</span>}
              {live && (
                <span
                  className="ml-2 rounded-sm bg-[#9bec00]/15 px-1.5 py-0.5 text-[9px] tracking-widest text-[#9bec00]"
                  title="Online status updates in real time over a WebSocket"
                >
                  LIVE
                </span>
              )}
            </p>
            {showOnline !== null && (
              <button
                type="button"
                role="switch"
                aria-checked={showOnline}
                onClick={toggleShowOnline}
                title={showOnline ? 'Friends can see when you are online' : 'You appear offline to friends'}
                className={`flex shrink-0 items-center gap-2 rounded-full px-3 py-1 text-xs font-bold transition ${
                  showOnline ? 'bg-[#9bec00]/15 text-[#9bec00]' : 'bg-[#1c1c1f] text-[#71717a]'
                }`}
              >
                <span className={`h-2 w-2 rounded-full ${showOnline ? 'bg-[#9bec00]' : 'bg-[#52525b]'}`} />
                {showOnline ? 'Online' : 'Appear offline'}
              </button>
            )}
          </div>
          {friends.length === 0 ? (
            <p className="mt-3 text-sm text-[#a1a1aa]">No friends yet — search for someone below.</p>
          ) : (
            <ul className="mt-2 divide-y divide-[#1c1c1f]">
              {friends.map((f) => (
                <li key={f.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#1c1c1f] font-bold text-[#9bec00] uppercase">
                      {f.username[0]}
                    </span>
                    <div className="min-w-0">
                    <p className="flex items-center gap-2 font-semibold text-white">
                      <span className="truncate" title={f.username}>
                        {f.username}
                      </span>
                      <OnlineDot userId={f.id} fallback={f} showOffline />
                    </p>
                    <p className="text-xs text-[#71717a]">
                      {f.total_xp.toLocaleString()} XP · {f.current_streak} day streak
                    </p>
                    </div>
                  </div>
                  <span className="flex shrink-0 flex-wrap justify-end gap-2">
                    {group && !memberIds.has(f.id) && (
                      <button
                        className={PRIMARY}
                        disabled={seatsLeft === 0}
                        onClick={() => run(() => inviteToGroup(f.username), `Invited ${f.username}`)}
                      >
                        Invite to group
                      </button>
                    )}
                    <button
                      className={DANGER}
                      onClick={() => confirm(`Remove ${f.username} from your friends?`) && run(() => removeFriend(f.id), `Removed ${f.username}`)}
                    >
                      Remove
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className={CARD}>
          <p className={LABEL}>Friend requests</p>
          {requests.incoming.length === 0 && requests.outgoing.length === 0 && (
            <p className="mt-3 text-sm text-[#a1a1aa]">No pending requests.</p>
          )}
          <ul className="mt-2 divide-y divide-[#1c1c1f]">
            {requests.incoming.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                <span className="min-w-0 truncate font-semibold text-white">{r.sender_username}</span>
                <span className="flex shrink-0 flex-wrap justify-end gap-2">
                  <button className={PRIMARY} onClick={() => run(() => respondToFriendRequest(r.id, 'accept'), `You're now friends with ${r.sender_username}`)}>
                    Accept
                  </button>
                  <button className={SECONDARY} onClick={() => run(() => respondToFriendRequest(r.id, 'reject'), 'Request declined')}>
                    Reject
                  </button>
                </span>
              </li>
            ))}
            {requests.outgoing.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                <span className="min-w-0 truncate font-semibold text-white">{r.receiver_username}</span>
                <span className="shrink-0 text-xs text-[#71717a]">request sent</span>
              </li>
            ))}
          </ul>
        </section>

        <section className={CARD}>
          <p className={LABEL}>Add friend</p>
          <div className="mt-3">
            <AddFriend onChange={refresh} />
          </div>
        </section>
        </div>
      </div>
    </div>
  )
}
