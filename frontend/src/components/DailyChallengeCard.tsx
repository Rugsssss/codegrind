import { Lightning } from '@pxlkit/gamification'
import { Check } from '@pxlkit/ui'
import { PixelFlicker } from '@pxlkit/ui-kit'
import { motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getDailyChallenge, type DailyChallenge } from '../lib/api'
import { DIFFICULTY_COLOR } from '../pages/Coding'
import GameIcon from './GameIcon'

function countdown(target: string, now: number) {
  const ms = Math.max(0, new Date(target).getTime() - now)
  const hours = Math.floor(ms / 3_600_000)
  const minutes = Math.floor((ms % 3_600_000) / 60_000)
  return `${hours}h ${String(minutes).padStart(2, '0')}m`
}

/** Today's challenge (same question for everyone), worth double XP on the first solve. */
export default function DailyChallengeCard() {
  const [daily, setDaily] = useState<DailyChallenge | null | undefined>(undefined)
  const [failed, setFailed] = useState(false)
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    getDailyChallenge()
      .then(setDaily)
      .catch(() => setFailed(true))
    const timer = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(timer)
  }, [])

  if (failed) {
    return <p className="mt-8 text-sm text-[#f87171]">Couldn't load today's challenge. Please refresh.</p>
  }
  if (!daily) return null

  const open = daily.status === 'OPEN'

  return (
    <motion.section
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      className={`card mt-8 border bg-base-200 ${open ? 'border-[#9bec00]/40' : 'border-base-300'}`}
    >
      <div className="card-body flex-row flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          {open ? (
            <PixelFlicker duration={2400} className="flex">
              <GameIcon icon={Lightning} color="gold" size={28} />
            </PixelFlicker>
          ) : (
            <GameIcon icon={Lightning} color="muted" size={28} />
          )}
          <div>
            <p className="text-xs font-bold tracking-wide text-[#9bec00] uppercase">
              Daily challenge · ×{daily.multiplier} XP
            </p>
            <div className="mt-1 flex items-center gap-3">
              <h2 className="text-xl font-extrabold text-white">{daily.question.title}</h2>
              <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${DIFFICULTY_COLOR[daily.question.difficulty]}`}>
                {daily.question.difficulty.toLowerCase()}
              </span>
            </div>
            <p className="mt-1 text-xs text-[#71717a]">new challenge in {countdown(daily.resets_at, now)}</p>
          </div>
        </div>

        {daily.status === 'OPEN' && (
          <Link
            to={`/coding/${daily.question.id}`}
            className="rounded-full bg-[#9bec00] px-5 py-2 text-sm font-bold text-black transition hover:brightness-110"
          >
            Solve for ×{daily.multiplier} XP →
          </Link>
        )}
        {daily.status === 'DONE' && (
          <span className="flex items-center gap-2 rounded-full bg-[#1c1c1f] px-4 py-2 text-sm font-bold text-[#9bec00]">
            <GameIcon icon={Check} size={14} /> Completed. See you tomorrow
          </span>
        )}
        {daily.status === 'ALREADY_SOLVED' && (
          <span className="rounded-full bg-[#1c1c1f] px-4 py-2 text-sm text-[#a1a1aa]">
            Already solved before, so no bonus today
          </span>
        )}
      </div>
    </motion.section>
  )
}
