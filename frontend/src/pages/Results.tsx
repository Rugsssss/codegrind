import { Fire } from '@pxlkit/gamification'
import GameIcon from '../components/GameIcon'
import { motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CARD, CountUp, LABEL, rise } from '../components/animations'
import GroupLeaderboard from '../components/GroupLeaderboard'
import LevelProgress from '../components/LevelProgress'
import Navbar from '../components/Navbar'
import {
  getFriendsActivity,
  getMyActivity,
  getMyProgress,
  type Activity,
  type FriendActivity,
  type Question,
  type UserProgress,
} from '../lib/api'

const DIFFICULTIES: Question['difficulty'][] = ['EASY', 'MEDIUM', 'HARD']
const DIFFICULTY_PILL: Record<Question['difficulty'], string> = {
  EASY: 'bg-[#27272a] text-white',
  MEDIUM: 'bg-[#9bec00] text-black',
  HARD: 'bg-[#f4f4f5] text-black',
}

const capitalize = (s: string) => s.charAt(0) + s.slice(1).toLowerCase()

function timeAgo(iso: string) {
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' })
  if (minutes < 60) return rtf.format(-minutes, 'minute')
  if (minutes < 60 * 24) return rtf.format(-Math.round(minutes / 60), 'hour')
  const days = Math.round(minutes / (60 * 24))
  if (days < 7) return rtf.format(-days, 'day')
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

function FriendFeed({ title, items }: { title: string; items: FriendActivity[] }) {
  return (
    <div className="mt-4">
      <p className="text-xs font-semibold text-[#71717a]">{title}</p>
      {items.length === 0 ? (
        <p className="mt-2 text-sm text-[#a1a1aa]">Nothing yet.</p>
      ) : (
        <ul className="divide-y divide-[#1c1c1f]">
          {items.slice(0, 4).map((f, i) => (
            <li key={i} className="flex items-start justify-between gap-3 py-3">
              <div className="min-w-0">
                <p className="font-semibold text-[#9bec00]">
                  {f.username} solved {f.question_title}
                </p>
                <p className="mt-1 text-xs text-[#71717a]">
                  {timeAgo(f.solved_at)} • {capitalize(f.difficulty)}
                </p>
              </div>
              <span className="shrink-0 text-xs whitespace-nowrap text-[#a1a1aa]">+{f.xp_earned} XP</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Bar({ percentage }: { percentage: number }) {
  return (
    <div className="h-2 rounded-full bg-[#1c1c1f]">
      <motion.div
        className="h-full rounded-full bg-[#9bec00]"
        initial={{ width: 0 }}
        animate={{ width: `${percentage}%` }}
        transition={{ duration: 1.1, delay: 0.4, ease: 'easeOut' }}
      />
    </div>
  )
}

function StatCard({
  step,
  label,
  value,
  suffix,
  note,
  icon,
}: {
  step: number
  label: string
  value: number
  suffix?: string
  note: string
  icon?: React.ReactNode
}) {
  return (
    <motion.div {...rise(step)} className={CARD}>
      <p className={`${LABEL} flex items-center gap-2`}>
        {icon}
        {label}
      </p>
      <p className="mt-3 text-4xl font-black text-white">
        <CountUp to={value} delay={0.2} />
        {suffix}
      </p>
      <p className="mt-1 text-sm text-[#a1a1aa]">{note}</p>
    </motion.div>
  )
}

export default function Results() {
  const navigate = useNavigate()
  const [progress, setProgress] = useState<UserProgress | null>(null)
  const [activity, setActivity] = useState<Activity[]>([])
  const [friends, setFriends] = useState<FriendActivity[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([getMyProgress(), getMyActivity(), getFriendsActivity()])
      .then(([p, a, f]) => {
        setProgress(p)
        setActivity(a)
        setFriends(f)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load progress'))
  }, [])

  if (error || !progress) {
    return (
      <div className="flex h-screen flex-col bg-black">
        <Navbar />
        <div className={`flex flex-1 items-center justify-center ${error ? 'text-[#f87171]' : 'text-[#9bec00]'}`}>
          {error ?? 'Loading...'}
        </div>
      </div>
    )
  }

  const completion = progress.total_questions
    ? Math.round((progress.questions_solved / progress.total_questions) * 100)
    : 0
  const topics = [...progress.topic_progress].sort(
    (a, b) => b.percentage - a.percentage || a.topic.localeCompare(b.topic),
  )
  const next = progress.continue_question

  return (
    <div className="min-h-screen bg-black text-[#f4f4f5]">
      <Navbar />

      <main className="mx-auto max-w-6xl space-y-6 p-6 sm:p-10">
        <motion.section {...rise(0)}>
          <h1 className="text-5xl font-black tracking-tight text-white">your progress.</h1>
          <p className="mt-2 text-[#a1a1aa]">keep the streak alive and pick up where you left off.</p>
        </motion.section>

        <motion.section {...rise(1)} className={CARD}>
          <LevelProgress level={progress.level} />
        </motion.section>

        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard step={1} label="Total XP" value={progress.total_xp} note="lifetime XP" />
          <StatCard
            step={2}
            label="Current streak"
            icon={<GameIcon icon={Fire} color={progress.current_streak > 0 ? 'gold' : 'muted'} size={14} />}
            value={progress.current_streak}
            suffix={progress.current_streak === 1 ? ' day' : ' days'}
            note={`longest: ${progress.longest_streak} ${progress.longest_streak === 1 ? 'day' : 'days'}`}
          />
          <StatCard
            step={3}
            label="Questions solved"
            value={progress.questions_solved}
            note={`${progress.questions_attempted} attempted`}
          />
          <StatCard
            step={4}
            label="Completion"
            value={completion}
            suffix="%"
            note={`${progress.questions_solved} of ${progress.total_questions} questions`}
          />
        </section>

        <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <motion.div {...rise(5)} className={`${CARD} flex flex-col`}>
            <p className={LABEL}>Continue where you left off</p>
            {next ? (
              <>
                <h2 className="mt-4 text-2xl font-extrabold text-white">{next.title}</h2>
                <div className="mt-auto flex flex-wrap items-end justify-between gap-4 pt-4">
                  <div>
                    <div className="flex items-center gap-4">
                      <span
                        className={`rounded-full px-4 py-1.5 text-xs font-bold ${DIFFICULTY_PILL[next.difficulty]}`}
                      >
                        {next.difficulty}
                      </span>
                      <span className="text-sm font-medium text-white">
                        <CountUp to={next.best_passed_tests} delay={0.3} /> / {next.total_tests} tests passed
                      </span>
                    </div>
                    <p className="mt-4 text-sm text-[#a1a1aa]">last worked {timeAgo(next.last_worked_at)}</p>
                  </div>
                  <motion.button
                    whileHover={{ scale: 1.03 }}
                    whileTap={{ scale: 0.97 }}
                    onClick={() => navigate(`/coding/${next.question_id}`)}
                    className="rounded-xl bg-[#9bec00] px-8 py-3 text-sm font-bold text-black uppercase hover:brightness-110"
                  >
                    Continue →
                  </motion.button>
                </div>
              </>
            ) : (
              <div className="my-auto space-y-4 pt-4">
                <p className="text-[#a1a1aa]">Nothing in progress — every question you've started is solved.</p>
                <Link to="/questions" className="inline-block text-sm font-bold text-[#9bec00] uppercase">
                  Find a new challenge →
                </Link>
              </div>
            )}
          </motion.div>

          <motion.div {...rise(6)} className={CARD}>
            <p className={LABEL}>Progress by difficulty</p>
            <div className="mt-5 space-y-5">
              {DIFFICULTIES.map((d) => {
                const solved = progress.solved_by_difficulty[d]
                const total = progress.total_by_difficulty[d]
                return (
                  <div key={d} className="grid grid-cols-[5rem_1fr_4rem] items-center gap-4 text-sm">
                    <span className="font-medium text-white">{capitalize(d)}</span>
                    <Bar percentage={total ? (solved / total) * 100 : 0} />
                    <span className="text-right font-bold text-[#9bec00]">
                      <CountUp to={solved} delay={0.4} /> / {total}
                    </span>
                  </div>
                )
              })}
            </div>
          </motion.div>
        </section>

        <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <motion.div {...rise(7)} className={`${CARD} flex flex-col`}>
            <p className={LABEL}>Topic progress</p>
            {/* Rows spread over the full height so the card matches the column beside it. */}
            <div className="mt-5 flex flex-1 flex-col justify-between gap-4">
              {topics.map((t) => (
                <div key={t.topic} className="grid grid-cols-[7rem_1fr_3rem] sm:grid-cols-[11rem_1fr_3.5rem] items-center gap-4 text-sm">
                  <span className="truncate font-medium text-white" title={t.topic}>
                    {t.topic}
                  </span>
                  <Bar percentage={t.percentage} />
                  <span className="text-right text-xs font-bold text-[#9bec00]">
                    {t.solved} / {t.total}
                  </span>
                </div>
              ))}
            </div>
          </motion.div>

          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
            <motion.div {...rise(8)} className={CARD}>
              <p className={LABEL}>Your recent activity</p>
              {activity.length === 0 ? (
                <p className="mt-4 text-sm text-[#a1a1aa]">No submissions yet.</p>
              ) : (
                <ul className="mt-2 divide-y divide-[#1c1c1f]">
                  {activity.map((a) => {
                    const solved = a.status === 'PASSED'
                    return (
                      <li key={a.submission_id}>
                        <button
                          onClick={() => navigate(`/submissions/${a.submission_id}`)}
                          className="flex w-full items-start justify-between gap-3 py-3 text-left transition hover:opacity-80"
                        >
                          <div className="min-w-0">
                            <p className={`font-semibold ${solved ? 'text-[#9bec00]' : 'text-white'}`}>
                              {solved ? 'Solved' : 'Worked on'} {a.question_title}
                            </p>
                            <p className="mt-1 text-xs text-[#71717a]">
                              {timeAgo(a.created_at)} •{' '}
                              {solved ? capitalize(a.difficulty) : `${a.passed_tests}/${a.total_tests} tests`}
                            </p>
                          </div>
                          <span className="shrink-0 text-xs whitespace-nowrap text-[#a1a1aa]">+{a.xp_earned} XP</span>
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </motion.div>

            <motion.div {...rise(9)} className={`${CARD} flex flex-col`}>
              <p className={LABEL}>Friends activity</p>
              <FriendFeed title="Your group" items={friends.filter((f) => f.in_group)} />
              <FriendFeed title="Other friends" items={friends.filter((f) => !f.in_group)} />
              <div className="mt-auto border-t border-[#1c1c1f] pt-4">
                <p className="text-xs text-[#a1a1aa]">Only question activity is shared — never code.</p>
                <Link to="/leaderboard" className="mt-3 inline-block text-xs font-bold text-[#9bec00] uppercase">
                  View friends leaderboard →
                </Link>
              </div>
            </motion.div>

            <motion.div {...rise(10)} className={`${CARD} sm:col-span-2`}>
              <p className={LABEL}>Group leaderboard</p>
              <div className="mt-3">
                <GroupLeaderboard />
              </div>
            </motion.div>
          </div>
        </section>
      </main>
    </div>
  )
}
