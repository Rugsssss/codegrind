import { Boots, Fire, LevelUp } from '@pxlkit/gamification'
import { Check } from '@pxlkit/ui'
import { PixelBounce, useToast } from '@pxlkit/ui-kit'
import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { CARD, CountUp, LABEL, rise } from '../components/animations'
import LevelProgress from '../components/LevelProgress'
import GameIcon from '../components/GameIcon'
import Navbar from '../components/Navbar'
import { getMyProgress, getSubmission, getUnsolvedQuestions, type Submission, type UserProgress } from '../lib/api'
import { DIFFICULTY_COLOR, TestResultRow } from './Coding'

const capitalize = (s: string) => s.charAt(0) + s.slice(1).toLowerCase()

const formatDate = (iso: string) =>
  new Date(iso).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })

export default function Submission() {
  const { submissionId } = useParams<{ submissionId: string }>()
  const navigate = useNavigate()
  const [submission, setSubmission] = useState<Submission | null>(null)
  const [progress, setProgress] = useState<UserProgress | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [expanded, setExpanded] = useState<Set<number>>(new Set())

  const { toast } = useToast()
  const toasted = useRef(false) // StrictMode runs effects twice in dev

  useEffect(() => {
    if (!submissionId) return
    Promise.all([getSubmission(submissionId), getMyProgress()])
      .then(([s, p]) => {
        setSubmission(s)
        setProgress(p)
        if (toasted.current) return
        toasted.current = true

        if (s.xp_earned > 0) {
          const leveledUp = s.xp_earned > p.level.xp_into_level
          toast.success({
            title: `+${s.xp_earned} XP`,
            message: leveledUp ? `Level ${p.level.level} reached!` : s.question_title,
            icon: <GameIcon icon={leveledUp ? LevelUp : Check} color={leveledUp ? 'gold' : 'lime'} size={18} />,
          })
        }
        const rewards = s.rewards ?? {}
        if (rewards.personal_best) {
          toast.success({
            title: 'New personal best!',
            message: `${rewards.personal_best.runtime_ms}ms (was ${rewards.personal_best.previous_ms}ms)`,
            icon: <GameIcon icon={Boots} color="lime" size={18} />,
          })
        }
        if (rewards.freeze_used) {
          toast.info({
            title: 'Streak freeze used',
            message: 'Your streak survived a missed day.',
            icon: <GameIcon icon={Fire} color="blue" size={18} />,
          })
        }
        // New badges are toasted by the navbar (useBadgeToasts), which covers
        // every way of earning one, not just submissions.
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load submission'))
  }, [submissionId])

  async function goToNextQuestion() {
    if (!submission) return
    const next = (await getUnsolvedQuestions()).find((q) => q.id !== submission.question)
    navigate(next ? `/coding/${next.id}` : '/questions')
  }

  function toggleExpanded(i: number) {
    setExpanded((prev) => {
      const next = new Set(prev)
      if (next.has(i)) next.delete(i)
      else next.add(i)
      return next
    })
  }

  if (error || !submission || !progress) {
    return (
      <div className="flex h-screen flex-col bg-black">
        <Navbar />
        <div className={`flex flex-1 items-center justify-center ${error ? 'text-[#f87171]' : 'text-[#9bec00]'}`}>
          {error ?? 'Loading...'}
        </div>
      </div>
    )
  }

  const passed = submission.status === 'PASSED'
  const verdict = passed
    ? { title: 'accepted', label: 'Solved', color: 'text-[#9bec00]' }
    : submission.passed_tests > 0
      ? { title: 'incomplete', label: 'Incomplete', color: 'text-[#facc15]' }
      : { title: 'failed', label: 'Failed', color: 'text-[#f87171]' }
  const bonusXp = (submission.rewards?.bonuses ?? []).reduce((sum, b) => sum + b.xp, 0)
  const xp = submission.xp_breakdown
  const nextMultiplier = Math.max(
    100 - Math.max(xp.attempt_number + 1 - xp.free_attempts, 0) * xp.attempt_penalty_percent,
    xp.min_attempt_multiplier_percent,
  )
  const tips = [
    !xp.full_solve &&
      xp.total_tests > 0 &&
      `Pass all ${xp.total_tests} tests to unlock the full ${xp.max_xp} XP — partial credit caps at ${xp.progress_xp_pool}.`,
    xp.attempt_multiplier_percent < 100 &&
      `The attempt penalty cost you ${xp.test_xp - xp.xp} XP. Use Run Code to test for free before submitting.`,
    !xp.full_solve &&
      nextMultiplier < xp.attempt_multiplier_percent &&
      `Your next submission is attempt #${xp.attempt_number + 1} and will earn ${nextMultiplier}% XP — make it count.`,
    xp.full_solve && xp.attempt_multiplier_percent === 100 && 'Clean solve — full XP with no attempt penalty.',
  ].filter((tip): tip is string => Boolean(tip))
  const topics = progress.topic_progress.filter((t) => submission.question_topics.includes(t.topic))

  return (
    <div className="min-h-screen bg-black text-[#f4f4f5]">
      <Navbar />

      <main className="mx-auto max-w-6xl space-y-8 p-6 sm:p-10">
        <motion.section {...rise(0)} className="flex flex-wrap items-start justify-between gap-6">
          <div>
            <motion.h1
              initial={{ opacity: 0, scale: 0.9, filter: 'blur(8px)' }}
              animate={{ opacity: 1, scale: 1, filter: 'blur(0px)' }}
              transition={{ type: 'spring', stiffness: 260, damping: 20 }}
              className={`origin-left text-5xl font-black tracking-tight sm:text-7xl ${verdict.color}`}
            >
              {verdict.title}.
            </motion.h1>
            <p className="mt-2 text-xl font-medium text-white">
              <CountUp to={submission.passed_tests} /> / {submission.total_tests} test cases passed
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <span
                className={`rounded-full px-4 py-2 text-xs font-bold ${DIFFICULTY_COLOR[submission.question_difficulty]}`}
              >
                {submission.question_difficulty}
              </span>
              {submission.question_topics.map((topic) => (
                <span key={topic} className="rounded-full bg-[#1c1c1f] px-4 py-2 text-xs font-medium text-white">
                  {topic}
                </span>
              ))}
            </div>
          </div>
          <div className="text-right">
            <p className={LABEL}>Total XP</p>
            <p className="mt-2 text-5xl font-black text-[#9bec00] sm:text-6xl">
              <CountUp to={progress.total_xp} delay={0.2} />
            </p>
            {submission.xp_earned > 0 && (
              <motion.div
                initial={{ opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 1.2 }}
                className="mt-1 flex justify-end"
              >
                <PixelBounce repeat={2} height={5} duration={650}>
                  <span className="text-sm font-bold text-[#9bec00]">
                    +{submission.xp_earned} from this submission
                  </span>
                </PixelBounce>
              </motion.div>
            )}
          </div>
        </motion.section>

        <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <motion.div {...rise(1)} className={CARD}>
            <p className={LABEL}>Submission summary</p>
            <div className="mt-6 flex items-start justify-between gap-4">
              <h2 className="text-2xl font-extrabold text-white">{submission.question_title}</h2>
              <span className={`text-xs font-bold uppercase ${verdict.color}`}>{verdict.label}</span>
            </div>
            <p className="mt-3 text-sm text-[#a1a1aa]">
              <span className="capitalize">{submission.language}</span> · submitted {formatDate(submission.created_at)}
            </p>
            {submission.question_progress && (
              <p className="mt-1 text-sm text-[#a1a1aa]">
                {submission.question_progress.first_solved_at &&
                  `first solved ${formatDate(submission.question_progress.first_solved_at)} · `}
                {submission.question_progress.attempt_count}{' '}
                {submission.question_progress.attempt_count === 1 ? 'attempt' : 'attempts'}
              </p>
            )}
            <p className={`mt-6 text-5xl font-black ${xp.xp > 0 ? 'text-[#9bec00]' : 'text-[#71717a]'}`}>
              +<CountUp to={xp.xp + bonusXp} delay={0.2} /> XP
            </p>
            <p className="mt-2 text-sm text-[#a1a1aa]">gained this submission</p>
            <p className="mt-6 text-2xl font-bold text-white">
              {submission.previous_xp_value ?? 0} →{' '}
              <CountUp from={submission.previous_xp_value ?? 0} to={xp.xp} delay={0.4} /> XP
            </p>
            <p className="mt-1 text-xs text-[#71717a]">
              {submission.previous_xp_value === null ? 'first attempt' : 'previous submission → this one'}
            </p>
            <div className="mt-6 border-t border-[#27272a] pt-5">
              <LevelProgress level={progress.level} gained={submission.xp_earned} />
            </div>
          </motion.div>

          <motion.div {...rise(2)} className={CARD}>
            <p className={LABEL}>XP breakdown</p>
            <dl className="mt-6 space-y-3 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-[#a1a1aa]">{capitalize(submission.question_difficulty)} question max</dt>
                <dd className="shrink-0 whitespace-nowrap font-bold text-white">{xp.max_xp} XP</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[#a1a1aa]">
                  {xp.full_solve
                    ? `All ${xp.total_tests} tests passed`
                    : `${xp.passed_tests}/${xp.total_tests} tests → partial pool ${xp.progress_xp_pool} × ${xp.passed_tests}/${xp.total_tests}`}
                </dt>
                <dd className={`shrink-0 whitespace-nowrap font-bold ${xp.full_solve ? 'text-[#9bec00]' : 'text-[#facc15]'}`}>{xp.test_xp} XP</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[#a1a1aa]">
                  Attempt #{xp.attempt_number}{' '}
                  <span className="text-[#71717a]">
                    {xp.attempt_number <= xp.free_attempts
                      ? '· free attempt'
                      : `· ${xp.attempt_number - xp.free_attempts} past the ${xp.free_attempts} free, −${xp.attempt_penalty_percent}% each`}
                  </span>
                </dt>
                <dd
                  className={`shrink-0 whitespace-nowrap font-bold ${xp.attempt_multiplier_percent === 100 ? 'text-[#9bec00]' : 'text-[#facc15]'}`}
                >
                  ×{xp.attempt_multiplier_percent}%
                </dd>
              </div>
              <div className="flex justify-between gap-4 border-t border-[#27272a] pt-3">
                <dt className="font-bold text-white">
                  {xp.test_xp} × {xp.attempt_multiplier_percent}%
                </dt>
                <dd className="shrink-0 whitespace-nowrap font-black text-white">= {xp.xp} XP</dd>
              </div>
              {(submission.rewards?.bonuses ?? []).map((bonus) => (
                <div key={bonus.label} className="flex justify-between gap-4">
                  <dt className="text-[#a1a1aa]">{bonus.label}</dt>
                  <dd className="shrink-0 whitespace-nowrap font-bold text-[#facc15]">+{bonus.xp} XP</dd>
                </div>
              ))}
              <div className="flex justify-between gap-4">
                <dt className="text-[#a1a1aa]">
                  Added to your total{' '}
                  <span className="text-[#71717a]">
                    ·{' '}
                    {xp.xp === 0
                      ? 'nothing to add'
                      : submission.xp_earned === 0
                        ? 'already earned — not added again'
                        : submission.xp_earned < xp.xp
                          ? 'rest earned earlier'
                          : submission.is_first_solve
                            ? 'first full solve'
                            : 'progress XP'}
                  </span>
                </dt>
                <dd className="shrink-0 whitespace-nowrap font-bold text-[#9bec00]">+{submission.xp_earned} XP</dd>
              </div>
            </dl>

            {tips.length > 0 && (
              <ul className="mt-5 space-y-2 rounded-xl bg-black p-4 text-xs text-[#d4d4d8]">
                {tips.map((tip) => (
                  <li key={tip} className="flex gap-2">
                    <span className="text-[#9bec00]">›</span>
                    {tip}
                  </li>
                ))}
              </ul>
            )}
          </motion.div>
        </section>

        <motion.section {...rise(3)} className={`${CARD} grid grid-cols-1 gap-6 md:grid-cols-2`}>
          <div>
            <p className={LABEL}>Progress impact</p>
            <div className="mt-5 space-y-5">
              {topics.map((t) => (
                <div key={t.topic} className="grid grid-cols-[6rem_1fr_3rem] items-center sm:grid-cols-[7rem_1fr_3rem] gap-4 text-sm">
                  <span className="truncate font-medium text-white">{t.topic}</span>
                  <div className="h-2 rounded-full bg-[#1c1c1f]">
                    <motion.div
                      className="h-full rounded-full bg-[#9bec00]"
                      initial={{ width: 0 }}
                      animate={{ width: `${t.percentage}%` }}
                      transition={{ duration: 1.1, delay: 0.5, ease: 'easeOut' }}
                    />
                  </div>
                  <span className="font-bold text-[#9bec00]">
                    <CountUp to={t.percentage} delay={0.5} />%
                  </span>
                </div>
              ))}
            </div>
          </div>
          <div className="flex flex-col justify-center gap-3">
            <p className="text-sm text-[#a1a1aa]">
              {passed
                ? 'Topic progress updated from this solve.'
                : `${submission.total_tests - submission.passed_tests} test cases left — topic progress updates once every case passes.`}
            </p>
            {submission.is_first_solve && (
              <motion.p
                initial={{ opacity: 0, scale: 0.6 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ type: 'spring', stiffness: 300, damping: 15, delay: 1.2 }}
                className="origin-left text-xl font-bold text-white"
              >
                +1 question solved
              </motion.p>
            )}
          </div>
        </motion.section>

        <motion.section {...rise(4)} className="flex flex-wrap gap-4">
          <motion.button
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.97 }}
            onClick={() => navigate(`/coding/${submission.question}`)}
            className="rounded-xl border border-[#27272a] bg-[#111113] px-10 py-3 text-sm font-bold text-white uppercase hover:bg-[#1c1c1f]"
          >
            {passed ? 'Solve again' : 'Back to question'}
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.97 }}
            onClick={goToNextQuestion}
            className="rounded-xl bg-[#9bec00] px-10 py-3 text-sm font-bold text-black uppercase hover:brightness-110"
          >
            Next question →
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.97 }}
            onClick={() => navigate('/dashboard')}
            className="rounded-xl border border-[#27272a] bg-[#111113] px-14 py-3 text-sm font-bold text-white uppercase hover:bg-[#1c1c1f]"
          >
            Home
          </motion.button>
        </motion.section>
        <motion.section {...rise(5)} className={CARD}>
          <p className={LABEL}>Test cases</p>
          <div className="mt-4 space-y-2">
            {submission.test_results.map((r, i) => (
              <TestResultRow
                key={i}
                index={i}
                result={r}
                expanded={expanded.has(i)}
                onToggle={() => toggleExpanded(i)}
              />
            ))}
          </div>
        </motion.section>
      </main>
    </div>
  )
}
