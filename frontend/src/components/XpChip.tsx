import { XpBar } from '@pxlkit/gamification'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getMyProgress, type UserProgress } from '../lib/api'
import { CountUp } from './animations'
import GameIcon from './GameIcon'

const LAST_XP_KEY = 'grind.lastSeenXp'

function readLastXp() {
  try {
    const value = sessionStorage.getItem(LAST_XP_KEY)
    return value === null ? null : Number(value)
  } catch {
    return null
  }
}

/** Level, title and XP in the navbar. The XP counts up from the value seen
 *  on the previous page, so any XP earned meanwhile visibly ticks up. */
export default function XpChip() {
  const [progress, setProgress] = useState<UserProgress | null>(null)
  const [from, setFrom] = useState<number | null>(null)

  useEffect(() => {
    getMyProgress()
      .then((data) => {
        setFrom(readLastXp() ?? data.total_xp)
        setProgress(data)
        try {
          sessionStorage.setItem(LAST_XP_KEY, String(data.total_xp))
        } catch {
          // Storage unavailable (private mode): the chip still shows, just without the count-up.
        }
      })
      .catch(() => setProgress(null)) // decorative: hide the chip rather than show an error
  }, [])

  if (!progress) return null

  const gained = from !== null && progress.total_xp > from

  return (
    <Link
      to="/results"
      title={`Level ${progress.level.level} ${progress.level.title}: ${progress.level.xp_for_next_level - progress.level.xp_into_level} XP to the next level`}
      className="hidden items-center gap-2 rounded-full bg-[#1c1c1f] px-3 py-1.5 text-xs text-[#a1a1aa] transition hover:bg-[#27272a] md:flex"
    >
      <GameIcon icon={XpBar} size={14} />
      <span>
        Lv <span className="font-pixel text-[10px] text-white">{progress.level.level}</span>
      </span>
      <span className="font-semibold text-white">{progress.level.title}</span>
      <span className={`font-bold ${gained ? 'text-[#9bec00]' : 'text-[#d4d4d8]'}`}>
        <CountUp from={from ?? progress.total_xp} to={progress.total_xp} delay={0.3} /> XP
      </span>
    </Link>
  )
}
