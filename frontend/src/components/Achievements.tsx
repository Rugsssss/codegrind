import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { PolarAngleAxis, PolarGrid, Radar, RadarChart, ResponsiveContainer } from 'recharts'
import { getBadges, getMyProgress, type Badge, type UserProgress } from '../lib/api'
import { CARD, LABEL } from './animations'
import BadgeIcon from './BadgeIcon'

/** Profile section: badges, topic mastery and the activity heatmap. */
export default function Achievements() {
  const [badges, setBadges] = useState<Badge[] | null>(null)
  const [progress, setProgress] = useState<UserProgress | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([getBadges(), getMyProgress()])
      .then(([b, p]) => {
        setBadges(b)
        setProgress(p)
      })
      .catch(() => setError("Couldn't load your achievements. Please refresh."))
  }, [])

  if (error) return <p className="mt-6 text-sm text-[#f87171]">{error}</p>
  if (!badges || !progress) return null

  const earned = badges.filter((b) => b.earned_at).length

  return (
    <div className="mt-6 space-y-6 text-[#f4f4f5]">
      <h2 className="text-2xl font-bold">achievements.</h2>

      <section className={CARD}>
        <div className="flex items-baseline justify-between">
          <p className={LABEL}>Badges</p>
          <p className="text-xs text-[#a1a1aa]">
            {earned} / {badges.length} unlocked
          </p>
        </div>
        {/* 21 badges = 3 even rows of 7; unlocked ones first. */}
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-7">
          {[...badges]
            .sort((a, b) => Number(!!b.earned_at) - Number(!!a.earned_at))
            .map((badge, i) => (
            <motion.div
              key={badge.code}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: i * 0.03 }}
              title={badge.description}
              className={`flex flex-col items-center rounded-xl p-3 text-center ${
                badge.earned_at ? 'bg-black ring-1 ring-[#facc15]/30' : 'bg-black/60'
              }`}
            >
              <BadgeIcon icon={badge.icon} earned={!!badge.earned_at} size={28} />
              <p className={`mt-2 text-xs font-bold ${badge.earned_at ? 'text-white' : 'text-[#71717a]'}`}>
                {badge.name}
              </p>
              <p className="mt-1 text-[11px] leading-snug text-[#71717a]">{badge.description}</p>
              <p className="mt-2 text-[10px] tracking-wide text-[#52525b] uppercase">
                {badge.earned_at ? new Date(badge.earned_at).toLocaleDateString() : 'Locked'}
              </p>
            </motion.div>
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <MasteryRadar topics={progress.topic_progress} />
        <ActivityHeatmap days={progress.activity_calendar} />
      </div>
    </div>
  )
}

// Mastery tier per topic, from the share of its questions solved.
function tier(percentage: number) {
  if (percentage >= 100) return { name: 'Master', level: 4 }
  if (percentage >= 67) return { name: 'Expert', level: 3 }
  if (percentage >= 34) return { name: 'Adept', level: 2 }
  if (percentage > 0) return { name: 'Apprentice', level: 1 }
  return { name: 'Novice', level: 0 }
}

function MasteryRadar({ topics }: { topics: UserProgress['topic_progress'] }) {
  const data = topics.filter((t) => t.total > 0)

  return (
    <section className={CARD}>
      <p className={LABEL}>Topic mastery</p>
      {data.length < 3 ? (
        <p className="mt-3 text-sm text-[#a1a1aa]">Solve questions across a few topics to see your skill shape.</p>
      ) : (
        <div className="mt-2 h-64" role="img" aria-label="Radar chart of percentage solved per topic">
          <ResponsiveContainer width="100%" height="100%">
            <RadarChart data={data} outerRadius="70%">
              <PolarGrid stroke="#27272a" />
              <PolarAngleAxis dataKey="topic" tick={{ fill: '#a1a1aa', fontSize: 10 }} />
              <Radar dataKey="percentage" stroke="#9bec00" fill="#9bec00" fillOpacity={0.25} isAnimationActive />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      )}
      <ul className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2">
        {data.map((t) => {
          const { name, level } = tier(t.percentage)
          return (
            <li key={t.topic} className="flex items-center justify-between gap-3">
              <span className="truncate text-[#d4d4d8]" title={t.topic}>
                {t.topic}
              </span>
              <span className={`shrink-0 text-xs ${level > 0 ? 'text-[#9bec00]' : 'text-[#71717a]'}`}>
                Lv <span className="font-pixel text-[9px]">{level}</span> {name}
              </span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

const HEAT = ['bg-[#1c1c1f]', 'bg-[#9bec00]/30', 'bg-[#9bec00]/60', 'bg-[#9bec00]']

// "2026-10-23" -> "Thu, 23 Oct 2026", parsed as a local date (new Date("2026-10-23")
// is UTC midnight and can show the previous day in negative-offset timezones).
function formatDay(iso: string) {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

type HeatDay = UserProgress['activity_calendar'][number]

function ActivityHeatmap({ days }: { days: UserProgress['activity_calendar'] }) {
  const total = days.reduce((sum, d) => sum + d.count, 0)
  const weeks = Array.from({ length: Math.ceil(days.length / 7) }, (_, w) => days.slice(w * 7, w * 7 + 7))
  const today = days[days.length - 1]?.date
  const activeDays = days.filter((d) => d.count > 0).length
  const best = days.reduce<HeatDay | null>((top, d) => (d.count > (top?.count ?? 0) ? d : top), null)
  const thisWeek = days.slice(-7).reduce((sum, d) => sum + d.count, 0)

  // Hovered square and where to draw its tooltip, relative to `wrapRef`.
  // The tooltip lives outside the scrolling grid so overflow can't clip it.
  const wrapRef = useRef<HTMLDivElement>(null)
  const [hover, setHover] = useState<{ day: HeatDay; x: number; y: number } | null>(null)

  function show(day: HeatDay, square: HTMLElement) {
    const wrap = wrapRef.current?.getBoundingClientRect()
    const box = square.getBoundingClientRect()
    if (!wrap) return
    setHover({ day, x: box.left - wrap.left + box.width / 2, y: box.top - wrap.top })
  }

  return (
    <section className={`${CARD} flex flex-col`}>
      <div className="flex items-baseline justify-between">
        <p className={LABEL}>Activity</p>
        <p className="text-xs text-[#a1a1aa]">{total} solves in the last 16 weeks</p>
      </div>
      <div ref={wrapRef} className="relative mt-4">
        {/* 16 week-columns that share the card's full width; squares scale with it. */}
        <div
          className="grid grid-cols-[repeat(16,minmax(0,1fr))] gap-1 pt-1"
          role="img"
          aria-label={`${total} accepted submissions in the last 16 weeks`}
          onMouseLeave={() => setHover(null)}
        >
          {weeks.map((week, w) => (
            <div key={w} className="flex flex-col gap-1">
              {week.map((day) => (
                <span
                  key={day.date}
                  onMouseEnter={(e) => show(day, e.currentTarget)}
                  className={`aspect-square w-full rounded-[3px] transition ${HEAT[Math.min(day.count, 3)]} ${
                    hover?.day.date === day.date ? 'ring-1 ring-white/70' : ''
                  }`}
                />
              ))}
            </div>
          ))}
        </div>

        {hover && (
          <div
            role="tooltip"
            className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-lg border border-[#27272a] bg-black px-2.5 py-1.5 text-xs shadow-lg"
            style={{ left: hover.x, top: hover.y - 6 }}
          >
            <span className={hover.day.count ? 'font-bold text-[#9bec00]' : 'text-[#a1a1aa]'}>
              {hover.day.count
                ? `${hover.day.count} ${hover.day.count === 1 ? 'solve' : 'solves'}`
                : 'No solves'}
            </span>
            <span className="text-[#a1a1aa]">
              {' '}
              {hover.day.date === today ? 'today' : `on ${formatDay(hover.day.date)}`}
            </span>
          </div>
        )}
      </div>
      <div className="mt-auto grid grid-cols-3 gap-3 pt-6 text-center">
        <HeatStat label="Active days" value={String(activeDays)} />
        <HeatStat label="Best day" value={best ? `${best.count} on ${formatDay(best.date).replace(/, \d{4}$/, '')}` : '–'} />
        <HeatStat label="This week" value={`${thisWeek} ${thisWeek === 1 ? 'solve' : 'solves'}`} />
      </div>

      <div className="mt-4 flex items-center justify-end gap-1 text-[10px] text-[#71717a]">
        less
        {HEAT.map((cls) => (
          <span key={cls} className={`h-2.5 w-2.5 rounded-[2px] ${cls}`} />
        ))}
        more
      </div>
    </section>
  )
}

function HeatStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-black px-3 py-3">
      <p className="text-[10px] font-bold tracking-wide text-[#71717a] uppercase">{label}</p>
      <p className="mt-1 truncate text-sm font-bold text-white" title={value}>
        {value}
      </p>
    </div>
  )
}

