import { Fire, Gem, XpBar } from '@pxlkit/gamification'
import { Check } from '@pxlkit/ui'
import { PixelFlicker, PixelSparkline, PixelStatCard } from '@pxlkit/ui-kit'
import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import type { UserProgress } from '../lib/api'
import GameIcon from './GameIcon'

/** Four headline numbers for the dashboard. PXLKIT stat cards (flat "linear"
 *  surface, no chrome of their own) inside the app's usual card shell. */
export default function DashboardStats({ progress }: { progress: UserProgress }) {
  const weekXp = progress.xp_last_7_days.reduce((sum, day) => sum + day.xp, 0)
  const { level, xp_into_level: into, xp_for_next_level: cost } = progress.level
  const streak = progress.current_streak
  const levelPct = Math.round((into / cost) * 100)
  const solvedPct = progress.total_questions
    ? Math.round((progress.questions_solved / progress.total_questions) * 100)
    : 0

  return (
    <section className="mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
      <Tile step={0}>
        <PixelStatCard
          bordered={false}
          tone="neutral"
          size="lg"
          label="Total XP"
          value={progress.total_xp.toLocaleString()}
          trend={`+${weekXp} this week`}
          icon={<GameIcon icon={Gem} color="gold" size={18} />}
        />
        {weekXp > 0 && (
        <PixelSparkline
          className="mt-auto w-full"
          aria-label={`XP per day for the last 7 days, ${weekXp} in total`}
          data={progress.xp_last_7_days.map((day, i) => ({ x: i, y: day.xp, label: day.date }))}
          tone="green"
          size="sm"
          showArea
        />
        )}
      </Tile>

      <Tile step={1}>
        <PixelStatCard
          bordered={false}
          tone="neutral"
          size="lg"
          label="Level"
          value={String(level)}
          trend={`${cost - into} XP to level ${level + 1}`}
          icon={<GameIcon icon={XpBar} size={18} />}
        />
        <TileBar percent={levelPct} label={`${levelPct}% of the way to level ${level + 1}`} />
      </Tile>

      <Tile step={2}>
        <PixelStatCard
          bordered={false}
          tone="neutral"
          size="lg"
          label="Day streak"
          value={String(streak)}
          trend={`best ${progress.longest_streak}${
            progress.streak_freezes
              ? ` · ${progress.streak_freezes} freeze${progress.streak_freezes === 1 ? '' : 's'}`
              : ''
          }`}
          icon={
            streak > 0 ? (
              <PixelFlicker duration={2600} className="flex">
                <GameIcon icon={Fire} color="gold" size={18} />
              </PixelFlicker>
            ) : (
              <GameIcon icon={Fire} color="muted" size={18} />
            )
          }
        />
        <div className="mx-4 mt-auto mb-4 flex gap-1.5" aria-label="Days with XP in the last week">
          {progress.xp_last_7_days.map((day) => (
            <span
              key={day.date}
              title={day.date}
              className={`h-2 flex-1 rounded-sm ${day.xp > 0 ? 'bg-[#facc15]' : 'bg-[#1c1c1f]'}`}
            />
          ))}
        </div>
      </Tile>

      <Tile step={3}>
        <PixelStatCard
          bordered={false}
          tone="neutral"
          size="lg"
          label="Solved"
          value={`${progress.questions_solved}/${progress.total_questions}`}
          trend={`${progress.questions_attempted} attempted`}
          icon={<GameIcon icon={Check} size={18} />}
        />
        <TileBar percent={solvedPct} label={`${solvedPct}% of questions solved`} />
      </Tile>
    </section>
  )
}

function Tile({ step, children }: { step: number; children: ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay: step * 0.05, ease: 'easeOut' }}
      className="card flex flex-col overflow-hidden border border-base-300 bg-base-200 px-2 py-1"
    >
      {children}
    </motion.div>
  )
}

/** Thin progress bar pinned to the bottom of a tile. */
function TileBar({ percent, label }: { percent: number; label: string }) {
  return (
    <div className="mx-4 mt-auto mb-4 h-2 overflow-hidden rounded-full bg-[#1c1c1f]" role="progressbar" aria-valuenow={percent} aria-label={label}>
      <motion.div
        className="h-full rounded-full bg-[#9bec00]"
        initial={{ width: 0 }}
        animate={{ width: `${percent}%` }}
        transition={{ duration: 0.8, delay: 0.3, ease: 'easeOut' }}
      />
    </div>
  )
}
