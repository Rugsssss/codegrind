import { Crown, Star } from '@pxlkit/gamification'
import { motion } from 'motion/react'
import GameIcon, { type GameColor } from './GameIcon'
import OnlineDot from './OnlineDot'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getGroup, getGroupLeaderboard, getMe, type Group, type LeaderboardRow } from '../lib/api'

// Top three get a pixel crown / stars in gold, silver and bronze.
const PODIUM: Record<number, [typeof Crown, GameColor]> = {
  1: [Crown, 'gold'],
  2: [Star, 'silver'],
  3: [Star, 'bronze'],
}

/** XP leaderboard for your group (max 4 people), or a nudge to make one. */
export default function GroupLeaderboard() {
  const [rows, setRows] = useState<LeaderboardRow[] | null>(null)
  const [group, setGroup] = useState<Group | null>(null)
  const [meId, setMeId] = useState<number | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    Promise.all([getGroupLeaderboard(), getGroup(), getMe()])
      .then(([r, g, me]) => {
        setRows(r)
        setGroup(g.group)
        setMeId(me.id)
      })
      .catch(() => setFailed(true))
  }, [])

  if (failed) return <p className="text-sm text-[#f87171]">Couldn't load the leaderboard. Please refresh.</p>
  if (!rows) return <p className="text-sm text-[#71717a]">Loading...</p>

  return (
    <div>
      {group && <p className="text-sm font-semibold text-white">{group.name}</p>}
      <ul className="mt-2 space-y-1">
        {rows.map((row, i) => {
          const me = row.id === meId
          return (
            <motion.li
              key={row.id}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.25, delay: 0.1 + i * 0.06 }}
              className={`flex items-center justify-between gap-3 rounded-xl px-4 py-3 ${me ? 'bg-[#1c1c1f]' : ''}`}
            >
              <div className="flex min-w-0 items-center gap-3">
                <span className={`font-pixel w-6 text-[10px] ${me ? 'text-[#9bec00]' : 'text-[#71717a]'}`}>
                  {String(row.rank).padStart(2, '0')}
                </span>
                <span className="flex w-4 shrink-0 justify-center">
                  {PODIUM[row.rank] && (
                    <GameIcon
                      icon={PODIUM[row.rank][0]}
                      color={PODIUM[row.rank][1]}
                      size={16}
                      label={`Rank ${row.rank}`}
                    />
                  )}
                </span>
                <span className={`truncate ${me ? 'font-bold text-white' : 'text-white'}`} title={row.username}>
                  {me ? 'You' : row.username}
                </span>
                {!me && <OnlineDot userId={row.id} fallback={row} />}
                <span className="hidden shrink-0 text-[10px] tracking-wide text-[#71717a] uppercase sm:inline">
                  {row.title}
                </span>
              </div>
              <span className="shrink-0 text-sm whitespace-nowrap text-[#a1a1aa]">{row.total_xp.toLocaleString()} XP</span>
            </motion.li>
          )
        })}
      </ul>
      {!group && (
        <p className="mt-3 text-sm text-[#a1a1aa]">
          You're not in a group yet.{' '}
          <Link to="/profile" className="font-bold text-[#9bec00]">
            Create one and invite up to 3 friends →
          </Link>
        </p>
      )}
    </div>
  )
}
