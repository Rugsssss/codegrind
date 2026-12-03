import { motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Navbar from '../components/Navbar'
import {
  getCompanies,
  getMe,
  getMyProgress,
  getQuestionSubmissions,
  getRecommendedQuestions,
  listQuestions,
  type Question,
} from '../lib/api'

const DIFFICULTY_PILL: Record<Question['difficulty'], string> = {
  EASY: 'bg-[#27272a] text-white',
  MEDIUM: 'bg-[#9bec00] text-black',
  HARD: 'bg-[#f4f4f5] text-black',
}

const PILL_SELECT =
  'cursor-pointer appearance-none rounded-full border border-[#27272a] bg-[#111113] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1c1c1f] focus:outline-none'

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: [value: string, text: string][]
  onChange: (value: string) => void
}) {
  return (
    <select aria-label={label} className={PILL_SELECT} value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map(([v, text]) => (
        <option key={v} value={v}>
          {label}: {text}
        </option>
      ))}
    </select>
  )
}

export default function QuestionsLibrary() {
  const navigate = useNavigate()
  const [questions, setQuestions] = useState<Question[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [companies, setCompanies] = useState<string[]>([])
  const [topics, setTopics] = useState<string[]>([])
  const [recommended, setRecommended] = useState<Set<number>>(new Set())
  const [targetCompany, setTargetCompany] = useState<string | null>(null)
  const [filters, setFilters] = useState({ search: '', company: '', topic: '', difficulty: '', solved: '' })

  useEffect(() => {
    getCompanies().then((o) => setCompanies(o.companies.map((c) => c.name)))
    getMyProgress().then((p) => setTopics(p.topic_progress.map((t) => t.topic)))
    getMe().then((me) => {
      if (!me.target_company) return
      setTargetCompany(me.target_company)
      setFilters((f) => ({ ...f, company: me.target_company! }))
      getRecommendedQuestions().then((qs) => setRecommended(new Set(qs.map((q) => q.id))))
    })
  }, [])

  useEffect(() => {
    let stale = false
    listQuestions(filters)
      .then((qs) => !stale && setQuestions(qs))
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load questions'))
    return () => {
      stale = true
    }
  }, [filters])

  function setFilter(key: keyof typeof filters) {
    return (value: string) => setFilters((f) => ({ ...f, [key]: value }))
  }

  async function openQuestion(q: Question) {
    if (!q.is_solved) return navigate(`/coding/${q.id}`)
    const solved = (await getQuestionSubmissions(q.id)).find((s) => s.status === 'PASSED')
    navigate(solved ? `/submissions/${solved.id}` : `/coding/${q.id}`)
  }

  return (
    <div className="min-h-screen bg-black text-[#f4f4f5]">
      <Navbar />

      <motion.main
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: 'easeOut' }}
        className="mx-auto max-w-6xl space-y-8 p-6 sm:p-10"
      >
        <section>
          <h1 className="text-5xl font-black tracking-tight text-white">all challenges.</h1>
          <p className="mt-2 text-[#a1a1aa]">find the next problem worth sweating over.</p>
        </section>

        <section className="flex flex-wrap items-center gap-3">
          <input
            type="search"
            placeholder="search questions..."
            value={filters.search}
            onChange={(e) => setFilter('search')(e.target.value)}
            className="w-full rounded-xl border border-[#27272a] bg-[#111113] px-4 py-3 text-sm text-white placeholder-[#71717a] focus:border-[#9bec00] focus:outline-none sm:w-[32rem]"
          />
          <FilterSelect
            label="Company"
            value={filters.company}
            onChange={setFilter('company')}
            options={[['', 'All'], ...companies.map((c): [string, string] => [c, c])]}
          />
          <FilterSelect
            label="Topic"
            value={filters.topic}
            onChange={setFilter('topic')}
            options={[['', 'All'], ...topics.map((t): [string, string] => [t, t])]}
          />
          <FilterSelect
            label="Difficulty"
            value={filters.difficulty}
            onChange={setFilter('difficulty')}
            options={[
              ['', 'All'],
              ['EASY', 'Easy'],
              ['MEDIUM', 'Medium'],
              ['HARD', 'Hard'],
            ]}
          />
          <FilterSelect
            label="Status"
            value={filters.solved}
            onChange={setFilter('solved')}
            options={[
              ['', 'All'],
              ['false', 'Unsolved'],
              ['true', 'Solved'],
            ]}
          />
        </section>

        <section className="overflow-x-auto rounded-2xl border border-[#1c1c1f] bg-[#111113] p-3 sm:p-6">
          {error ? (
            <p className="text-[#f87171]">{error}</p>
          ) : !questions ? (
            <p className="text-[#9bec00]">Loading...</p>
          ) : questions.length === 0 ? (
            <p className="text-[#a1a1aa]">No questions match these filters.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="text-xs font-bold tracking-wide text-[#a1a1aa] uppercase">
                  <th className="pr-3 pb-4 font-bold">
                    <span className="sr-only sm:not-sr-only">Status</span>
                  </th>
                  <th className="pr-3 pb-4 font-bold">Question</th>
                  <th className="hidden pb-4 font-bold md:table-cell">Topic</th>
                  <th className="pr-3 pb-4 font-bold sm:pr-4">Difficulty</th>
                  <th className="pb-4 font-bold">XP</th>
                </tr>
              </thead>
              <tbody>
                {questions.map((q) => (
                  <tr
                    key={q.id}
                    onClick={() => openQuestion(q)}
                    className="cursor-pointer border-t border-[#1c1c1f] transition hover:bg-[#18181b]"
                  >
                    <td className="py-5 pr-3 pl-1">
                      {q.is_solved ? (
                        <span className="font-bold text-[#9bec00]" aria-label="Solved">
                          ✓
                        </span>
                      ) : (
                        <span
                          className="inline-block h-2.5 w-2.5 rounded-full border-2 border-[#a1a1aa]"
                          aria-label="Unsolved"
                        />
                      )}
                    </td>
                    <td className="py-5 pr-3 sm:pr-4">
                      <span className="font-semibold text-white">{q.title}</span>
                      {recommended.has(q.id) && (
                        <span className="mt-1.5 block w-fit rounded-full border border-[#9bec00]/40 px-2 py-0.5 text-[10px] font-bold tracking-wide whitespace-nowrap text-[#9bec00] uppercase sm:mt-0 sm:ml-3 sm:inline">
                          ★ {targetCompany} pick
                        </span>
                      )}
                    </td>
                    <td className="hidden py-5 pr-4 text-[#a1a1aa] md:table-cell">{q.topics.join(', ')}</td>
                    <td className="py-5 pr-3 sm:pr-4">
                      <span className={`rounded-full px-2.5 py-1.5 text-xs font-bold whitespace-nowrap capitalize sm:px-4 ${DIFFICULTY_PILL[q.difficulty]}`}>
                        {q.difficulty.toLowerCase()}
                      </span>
                    </td>
                    <td className="py-5 font-bold whitespace-nowrap text-[#9bec00]">+{q.max_xp}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </motion.main>
    </div>
  )
}
