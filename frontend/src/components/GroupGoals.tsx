import { Trophy } from '@pxlkit/gamification'
import { PixelBounce, useToast } from '@pxlkit/ui-kit'
import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '@/api'
import { createGroupGoal, deleteGroupGoal, getGroupGoals, type GroupGoal } from '../lib/api'
import { LABEL } from './animations'
import GameIcon from './GameIcon'

const BUTTON = 'shrink-0 whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-bold disabled:opacity-50'
const PRIMARY = `${BUTTON} bg-[#9bec00] text-black hover:brightness-110`
const SECONDARY = `${BUTTON} bg-[#1c1c1f] text-white hover:bg-[#27272a]`
const INPUT =
  'min-w-0 rounded-xl border border-[#27272a] bg-black px-3 py-2 text-sm text-white placeholder-[#71717a] focus:border-[#9bec00] focus:outline-none'

const STATUS_STYLE: Record<GroupGoal['status'], string> = {
  ACTIVE: 'bg-[#1c1c1f] text-[#9bec00]',
  COMPLETED: 'bg-[#9bec00] text-black',
  EXPIRED: 'bg-[#1c1c1f] text-[#71717a]',
}

const EMPTY_FORM = { title: '', target_count: 5, difficulty: '', deadline: '' }

/** Shared goals for the group: room-wide targets with per-member progress. */
export default function GroupGoals() {
  const [goals, setGoals] = useState<GroupGoal[] | null>(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { toast } = useToast()

  const refresh = useCallback(() => {
    getGroupGoals()
      .then(setGoals)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load goals'))
  }, [])

  useEffect(refresh, [refresh])

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setError(null)
    try {
      await action()
      refresh()
      return true
    } catch (err) {
      // Field errors ({"target_count": ["..."]}) aren't in err.message.
      const fieldMessage =
        err instanceof ApiError ? Object.values(err.data).flat().find((v) => typeof v === 'string') : undefined
      setError(fieldMessage ?? (err instanceof Error ? err.message : 'Something went wrong'))
      return false
    } finally {
      setBusy(false)
    }
  }

  async function submit() {
    const ok = await run(() => createGroupGoal(form))
    if (ok) {
      toast.success('Goal set', 'Every solve by the group now counts toward it.')
      setForm(EMPTY_FORM)
      setShowForm(false)
    }
  }

  const today = new Date().toISOString().slice(0, 10)

  return (
    <div className="mt-5 border-t border-[#1c1c1f] pt-4">
      <div className="flex items-center justify-between">
        <div>
          <p className={LABEL}>Shared goals</p>
          {goals?.some((goal) => goal.status === 'ACTIVE') && (
            <p className="mt-1 text-xs text-[#9bec00]">Active goal: every solve earns +10% XP</p>
          )}
        </div>
        {!showForm && (
          <button className={SECONDARY} onClick={() => setShowForm(true)}>
            + New goal
          </button>
        )}
      </div>

      {error && <p className="mt-2 text-sm text-[#f87171]">{error}</p>}

      {showForm && (
        <div className="mt-3 space-y-2 rounded-xl bg-black p-3">
          <input
            className={`${INPUT} w-full`}
            placeholder="goal name (optional), e.g. Medium mastery week"
            maxLength={80}
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
          />
          <div className="flex flex-wrap items-center gap-2 text-sm text-[#a1a1aa]">
            <span>Solve</span>
            <input
              className={`${INPUT} w-16`}
              type="number"
              min={1}
              max={50}
              value={form.target_count}
              onChange={(e) => setForm({ ...form, target_count: Number(e.target.value) })}
              aria-label="target number of questions"
            />
            <select
              className={INPUT}
              value={form.difficulty}
              onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
              aria-label="difficulty"
            >
              <option value="">any</option>
              <option value="EASY">easy</option>
              <option value="MEDIUM">medium</option>
              <option value="HARD">hard</option>
            </select>
            <span>questions by</span>
            <input
              className={INPUT}
              type="date"
              min={today}
              value={form.deadline}
              onChange={(e) => setForm({ ...form, deadline: e.target.value })}
              aria-label="deadline (optional)"
            />
          </div>
          <div className="flex gap-2">
            <button className={PRIMARY} disabled={busy} onClick={submit}>
              Set goal
            </button>
            <button
              className={SECONDARY}
              onClick={() => {
                setShowForm(false)
                setError(null)
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {goals === null && !error && <p className="mt-3 text-sm text-[#71717a]">Loading goals…</p>}

      {goals?.length === 0 && !showForm && (
        <p className="mt-3 text-sm text-[#a1a1aa]">
          No goals yet. Set one and every solve by the group counts toward it.
        </p>
      )}

      <ul className="mt-3 space-y-3">
        {goals?.map((goal) => {
          const percent = Math.min(100, Math.round((goal.progress / goal.target_count) * 100))
          return (
            <li key={goal.id} className="rounded-xl bg-black p-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate font-semibold text-white" title={goal.title}>
                    {goal.title}
                  </p>
                  <p className="mt-0.5 text-xs text-[#71717a]">
                    {goal.difficulty ? `${goal.difficulty.toLowerCase()} only · ` : ''}
                    {goal.deadline ? `due ${goal.deadline}` : 'no deadline'}
                    {goal.created_by ? ` · set by ${goal.created_by}` : ''}
                  </p>
                </div>
                <span className="flex shrink-0 items-center gap-2">
                  {goal.status === 'COMPLETED' && (
                    <PixelBounce repeat={2} height={4} duration={700}>
                      <GameIcon icon={Trophy} color="gold" size={18} label="Goal reached" />
                    </PixelBounce>
                  )}
                  <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${STATUS_STYLE[goal.status]}`}>
                    {goal.status === 'COMPLETED' ? 'DONE' : goal.status}
                  </span>
                </span>
              </div>

              <div className="mt-3 flex items-center gap-3">
                <div
                  className="h-2 flex-1 overflow-hidden rounded-full bg-[#1c1c1f]"
                  role="progressbar"
                  aria-valuenow={goal.progress}
                  aria-valuemax={goal.target_count}
                  aria-label={`${goal.title} progress`}
                >
                  <div className="h-full rounded-full bg-[#9bec00] transition-all" style={{ width: `${percent}%` }} />
                </div>
                <span className="shrink-0 text-xs font-bold text-white">
                  {goal.progress} / {goal.target_count}
                </span>
              </div>

              <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#a1a1aa]">
                {goal.members.map((m) => (
                  <span key={m.username}>
                    {m.username} <span className="font-semibold text-white">{m.solved}</span>
                  </span>
                ))}
              </div>

              {goal.can_delete && (
                <button
                  className="mt-2 text-xs text-[#71717a] hover:text-[#f87171]"
                  disabled={busy}
                  onClick={async () => {
                    if (await run(() => deleteGroupGoal(goal.id))) toast.info('Goal deleted')
                  }}
                >
                  Delete goal
                </button>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
