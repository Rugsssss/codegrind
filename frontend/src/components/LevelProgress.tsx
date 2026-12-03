import { LevelUp, XpBar } from '@pxlkit/gamification'
import { PixelBounce } from '@pxlkit/ui-kit'
import { motion } from 'motion/react'
import GameIcon from './GameIcon'
import type { UserProgress } from '../lib/api'
import { CountUp } from './animations'

/** Level + animated XP bar. Pass `gained` (XP just earned) to animate from the
 * pre-submission position, with a "level up" sweep when it crossed a level. */
export default function LevelProgress({ level, gained = 0 }: { level: UserProgress['level']; gained?: number }) {
  const { xp_into_level: into, xp_for_next_level: cost } = level
  const leveledUp = gained > into
  const startInto = leveledUp ? 0 : into - gained
  const pct = (into / cost) * 100

  return (
    <div>
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <GameIcon icon={XpBar} size={22} />
          <span className="text-2xl font-black text-white">
            Level{' '}
            {/* Press Start 2P sits high on the line; nudge it onto the text baseline. */}
            <span className="font-pixel relative top-[3px] text-lg">{level.level}</span>
          </span>
          <span className="text-xs font-bold tracking-wide text-[#a1a1aa] uppercase">{level.title}</span>
          {leveledUp && (
            <motion.span
              initial={{ opacity: 0, scale: 0.5 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ type: 'spring', stiffness: 300, damping: 14, delay: 0.9 }}
            >
              <PixelBounce repeat={3} height={6} duration={700}>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#9bec00] px-3 py-1 text-xs font-black text-black uppercase">
                  <GameIcon icon={LevelUp} color="white" size={14} />
                  Level up!
                </span>
              </PixelBounce>
            </motion.span>
          )}
        </div>
        <span className="text-sm font-bold text-[#9bec00]">
          <CountUp from={startInto} to={into} delay={0.4} /> / {cost} XP
        </span>
      </div>
      <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-[#1c1c1f]">
        <motion.div
          className="h-full rounded-full bg-[#9bec00]"
          initial={{ width: `${(startInto / cost) * 100}%` }}
          animate={{ width: leveledUp ? ['0%', '100%', '0%', `${pct}%`] : `${pct}%` }}
          transition={
            leveledUp
              ? { duration: 1.6, delay: 0.4, times: [0, 0.45, 0.46, 1], ease: 'easeOut' }
              : { duration: 1.1, delay: 0.4, ease: 'easeOut' }
          }
        />
      </div>
      <p className="mt-2 text-xs text-[#71717a]">
        {cost - into} XP to level {level.level + 1}
      </p>
    </div>
  )
}
