import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../api'

interface Topic { id: number; name: string }
interface ManagedQuestion {
  id: number
  title: string
  description: string
  difficulty: 'EASY' | 'MEDIUM' | 'HARD'
  is_published: boolean
  source_name: string
  topics: Topic[]
  test_count: number
  public_test_count: number
  hidden_test_count: number
}
interface ManagedTest {
  id: number
  description: string
  property_name: string
  input_data: Record<string, unknown>
  expected_output: unknown
  order: number
  is_hidden: boolean
}
interface Summary { total_questions: number; published_questions: number; draft_questions: number }
interface QuestionForm {
  title: string
  description: string
  difficulty: ManagedQuestion['difficulty']
  topic_ids: number[]
}
interface TestForm {
  description: string
  property_name: string
  input_data: string
  expected_output: string
  order: number
  is_hidden: boolean
}

const EMPTY_QUESTION: QuestionForm = { title: '', description: '', difficulty: 'EASY', topic_ids: [] }
const EMPTY_TEST: TestForm = {
  description: '', property_name: '', input_data: '{"numbers":[2,7],"target":9}',
  expected_output: '[0,1]', order: 1, is_hidden: false,
}
const INPUT = 'w-full rounded-xl border border-[#303035] bg-[#171719] p-3 text-sm text-white outline-none focus:border-[#9bec00]'
const BUTTON = 'rounded-xl px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-40'

function message(error: unknown): string {
  if (error instanceof ApiError) {
    const details = error.data.detail
    if (Array.isArray(details)) return details.map(String).join(' ')
    if (typeof details === 'string') return details
    const fieldErrors = Object.entries(error.data).map(([field, value]) =>
      `${field}: ${Array.isArray(value) ? value.join(', ') : String(value)}`,
    )
    return fieldErrors.join(' | ') || error.message
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}

export default function Moderator() {
  const [access, setAccess] = useState<'loading' | 'allowed' | 'denied'>('loading')
  const [questions, setQuestions] = useState<ManagedQuestion[]>([])
  const [topics, setTopics] = useState<Topic[]>([])
  const [summary, setSummary] = useState<Summary | null>(null)
  const [selected, setSelected] = useState<number | null>(null)
  const [editingTest, setEditingTest] = useState<number | null>(null)
  const [tests, setTests] = useState<ManagedTest[]>([])
  const [questionForm, setQuestionForm] = useState<QuestionForm>(EMPTY_QUESTION)
  const [testForm, setTestForm] = useState<TestForm>(EMPTY_TEST)
  const [isCreating, setIsCreating] = useState(false)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function refresh() {
    const [questionRows, topicRows, stats] = await Promise.all([
      api<ManagedQuestion[]>('/moderation/questions/'),
      api<Topic[]>('/moderation/topics/'),
      api<Summary>('/moderation/summary/'),
    ])
    setQuestions(questionRows)
    setTopics(topicRows)
    setSummary(stats)
  }

  useEffect(() => {
    let active = true
    api<{ is_moderator: boolean }>('/moderation/me/')
      .then(async ({ is_moderator }) => {
        if (!active) return
        if (!is_moderator) { setAccess('denied'); return }
        setAccess('allowed')
        await refresh()
      })
      .catch(() => { if (active) setAccess('denied') })
    return () => { active = false }
  }, [])

  const current = questions.find((question) => question.id === selected) ?? null

  function selectQuestion(question: ManagedQuestion) {
    setSelected(question.id)
    setIsCreating(false)
    setEditingTest(null)
    setError('')
    setNotice('')
    setQuestionForm({
      title: question.title,
      description: question.description,
      difficulty: question.difficulty,
      topic_ids: question.topics.map((topic) => topic.id),
    })
    setTestForm(EMPTY_TEST)
    api<ManagedTest[]>(`/moderation/questions/${question.id}/tests/`)
      .then(setTests)
      .catch((err) => setError(message(err)))
  }

  function newQuestion() {
    setSelected(null)
    setIsCreating(true)
    setTests([])
    setQuestionForm(EMPTY_QUESTION)
    setTestForm(EMPTY_TEST)
    setError('')
    setNotice('')
  }

  async function perform(action: () => Promise<void>, success: string) {
    setWorking(true)
    setError('')
    setNotice('')
    try {
      await action()
      await refresh()
      setNotice(success)
    } catch (err) {
      setError(message(err))
    } finally {
      setWorking(false)
    }
  }

  function toggleTopic(id: number) {
    setQuestionForm((previous) => ({
      ...previous,
      topic_ids: previous.topic_ids.includes(id)
        ? previous.topic_ids.filter((topicId) => topicId !== id)
        : [...previous.topic_ids, id],
    }))
  }

  async function saveQuestion() {
    await perform(async () => {
      if (isCreating) {
        const created = await api<ManagedQuestion>('/moderation/questions/', {
          method: 'POST', body: questionForm,
        })
        setIsCreating(false)
        setSelected(created.id)
        setTests([])
      } else if (selected !== null) {
        await api(`/moderation/questions/${selected}/`, { method: 'PATCH', body: questionForm })
      }
    }, isCreating ? 'Draft question created. Add its tests before publishing.' : 'Question updated.')
  }

  async function togglePublication() {
    if (!current) return
    const next = current.is_published ? 'unpublish' : 'publish'
    await perform(async () => {
      await api(`/moderation/questions/${current.id}/${next}/`, { method: 'POST' })
    }, next === 'publish' ? 'Question is now live in the student catalogue.' : 'Question is now a draft.')
  }

  async function saveTest() {
    if (selected === null) return
    let parsedInput: unknown
    let parsedExpected: unknown
    try {
      parsedInput = JSON.parse(testForm.input_data)
      parsedExpected = JSON.parse(testForm.expected_output)
    } catch {
      setError('Enter valid JSON for both inputs and expected output.')
      return
    }
    if (parsedInput === null || typeof parsedInput !== 'object' || Array.isArray(parsedInput)) {
      setError('Test inputs must be a JSON object, such as {"value": 3}.')
      return
    }
    const body = {
      description: testForm.description,
      property_name: testForm.property_name,
      input_data: parsedInput,
      expected_output: parsedExpected,
      order: testForm.order,
      is_hidden: testForm.is_hidden,
    }
    await perform(async () => {
      if (editingTest === null) {
        await api(`/moderation/questions/${selected}/tests/`, { method: 'POST', body })
      } else {
        await api(`/moderation/tests/${editingTest}/`, { method: 'PATCH', body })
      }
      setTests(await api<ManagedTest[]>(`/moderation/questions/${selected}/tests/`))
      setEditingTest(null)
      setTestForm(EMPTY_TEST)
    }, 'Test case saved.')
  }

  async function deleteTest(id: number) {
    if (selected === null || !window.confirm('Delete this test case?')) return
    await perform(async () => {
      await api(`/moderation/tests/${id}/`, { method: 'DELETE' })
      setTests(await api<ManagedTest[]>(`/moderation/questions/${selected}/tests/`))
    }, 'Test case deleted.')
  }

  function editTest(test: ManagedTest) {
    setEditingTest(test.id)
    setTestForm({
      description: test.description,
      property_name: test.property_name,
      input_data: JSON.stringify(test.input_data, null, 2),
      expected_output: JSON.stringify(test.expected_output, null, 2),
      order: test.order,
      is_hidden: test.is_hidden,
    })
  }

  if (access === 'loading') return <div className="min-h-screen bg-black p-10 text-[#a1a1aa]">Checking moderator access...</div>
  if (access === 'denied') return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-5 bg-black p-8 text-center text-white">
      <span className="text-3xl font-black text-[#9bec00]">grind//</span>
      <h1 className="text-3xl font-black">Restricted area.</h1>
      <p className="max-w-md text-[#a1a1aa]">This console is for content moderators only. Sign in with a moderator account to access it.</p>
      <Link to="/dashboard" className={`${BUTTON} bg-[#9bec00] text-black`}>Back to home</Link>
    </main>
  )

  return (
    <main className="min-h-screen bg-black text-[#f4f4f5]">
      <header className="border-b border-[#27272a] px-6 py-5">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
          <Link to="/dashboard" className="text-2xl font-black tracking-tight text-[#9bec00]">grind//</Link>
          <div className="flex items-center gap-4 text-sm">
            <span className="rounded-full border border-[#9bec00]/40 px-3 py-1 font-bold text-[#9bec00]">CONTENT MODERATOR</span>
            <Link to="/dashboard" className="text-[#a1a1aa] hover:text-white">Home ↗</Link>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl space-y-7 p-6 md:p-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-4xl font-black tracking-tight sm:text-5xl">manage challenges.</h1>
            <p className="mt-2 text-sm text-[#a1a1aa]">Write, test, and publish CodeGrind questions without changing source files.</p>
          </div>
          <button className={`${BUTTON} bg-[#9bec00] text-black hover:bg-[#b7ff45]`} onClick={newQuestion}>
            + New question
          </button>
        </div>

        <section className="grid grid-cols-3 gap-3">
          {[
            ['TOTAL', summary?.total_questions ?? '–'],
            ['PUBLISHED', summary?.published_questions ?? '–'],
            ['DRAFTS', summary?.draft_questions ?? '–'],
          ].map(([label, value]) => (
            <div key={label} className="rounded-2xl border border-[#27272a] bg-[#111113] p-5">
              <p className="text-xs font-bold tracking-wider text-[#a1a1aa]">{label}</p>
              <p className="mt-2 text-3xl font-black text-[#9bec00]">{value}</p>
            </div>
          ))}
        </section>

        {error && <div role="alert" className="rounded-xl border border-red-900 bg-red-950/50 p-4 text-sm text-red-300">{error}</div>}
        {notice && <div role="status" className="rounded-xl border border-lime-700 bg-lime-950/30 p-4 text-sm text-[#b7ff45]">{notice}</div>}

        <div className="grid items-start gap-6 lg:grid-cols-[minmax(270px,360px)_minmax(0,1fr)]">
          <section className="overflow-hidden rounded-2xl border border-[#27272a] bg-[#111113]">
            <div className="border-b border-[#27272a] p-5 text-lg font-bold">Question catalogue</div>
            <div className="max-h-[70vh] overflow-y-auto">
              {questions.map((question) => (
                <button
                  key={question.id}
                  onClick={() => selectQuestion(question)}
                  className={`w-full border-b border-[#27272a] p-4 text-left transition hover:bg-[#222225] ${selected === question.id ? 'bg-[#232820]' : ''}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="font-semibold">{question.title}</span>
                    <span className={`shrink-0 rounded-md px-2 py-1 text-[10px] font-bold ${question.is_published ? 'bg-[#294508] text-[#b7ff45]' : 'bg-[#333338] text-[#d4d4d8]'}`}>
                      {question.is_published ? 'LIVE' : 'DRAFT'}
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-[#a1a1aa]">{question.difficulty} · {question.test_count} tests · {question.source_name}</p>
                </button>
              ))}
              {questions.length === 0 && <p className="p-5 text-sm text-[#a1a1aa]">No questions yet.</p>}
            </div>
          </section>

          <section className="space-y-5">
            {(isCreating || current) ? (
              <>
                <section className="space-y-4 rounded-2xl border border-[#27272a] bg-[#111113] p-5 sm:p-7">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-xl font-bold">{isCreating ? 'Create a draft' : `Edit question #${selected}`}</h2>
                    {current && <button disabled={working} onClick={togglePublication} className={`${BUTTON} ${current.is_published ? 'bg-[#2b2b30] text-white' : 'bg-[#9bec00] text-black'}`}>
                      {current.is_published ? 'Unpublish' : 'Publish question'}
                    </button>}
                  </div>
                  {current?.is_published && <p className="text-xs text-[#facc15]">Unpublish before changing metadata or tests. Previously earned XP remains intact.</p>}
                  <label className="block space-y-2 text-sm font-semibold">Title
                    <input aria-label="Question title" className={INPUT} disabled={!!current?.is_published} value={questionForm.title} onChange={(event) => setQuestionForm({ ...questionForm, title: event.target.value })} placeholder="e.g. Two Sum" />
                  </label>
                  <label className="block space-y-2 text-sm font-semibold">Description
                    <textarea aria-label="Question description" className={`${INPUT} min-h-36`} disabled={!!current?.is_published} value={questionForm.description} onChange={(event) => setQuestionForm({ ...questionForm, description: event.target.value })} placeholder="Explain the task and required function contract..." />
                  </label>
                  <label className="block space-y-2 text-sm font-semibold">Difficulty
                    <select className={INPUT} disabled={!!current?.is_published} value={questionForm.difficulty} onChange={(event) => setQuestionForm({ ...questionForm, difficulty: event.target.value as QuestionForm['difficulty'] })}>
                      <option value="EASY">Easy</option><option value="MEDIUM">Medium</option><option value="HARD">Hard</option>
                    </select>
                  </label>
                  <div>
                    <p className="mb-2 text-sm font-semibold">Topics (select at least one)</p>
                    <div className="flex flex-wrap gap-2">
                      {topics.map((topic) => (
                        <button key={topic.id} type="button" disabled={!!current?.is_published} onClick={() => toggleTopic(topic.id)} className={`${BUTTON} border ${questionForm.topic_ids.includes(topic.id) ? 'border-[#9bec00] bg-[#2a390e] text-[#9bec00]' : 'border-[#303035] bg-[#171719] text-[#a1a1aa]'}`}>
                          {topic.name}
                        </button>
                      ))}
                    </div>
                  </div>
                  <button disabled={working || !!current?.is_published} onClick={saveQuestion} className={`${BUTTON} bg-[#9bec00] text-black hover:bg-[#b7ff45]`}>
                    {working ? 'Saving...' : isCreating ? 'Create draft' : 'Save question'}
                  </button>
                </section>

                {current && <section className="space-y-4 rounded-2xl border border-[#27272a] bg-[#111113] p-5 sm:p-7">
                  <div>
                    <h2 className="text-xl font-bold">Test cases</h2>
                    <p className="mt-1 text-sm text-[#a1a1aa]">Publishing requires at least one public sample and one hidden grading test. Function name must match the Python function users write.</p>
                  </div>
                  <div className="space-y-2">
                    {tests.map((test) => (
                      <div key={test.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#303035] bg-[#171719] p-3">
                        <div className="min-w-0">
                          <p className="font-semibold">#{test.order} · {test.property_name} <span className={`ml-2 text-xs ${test.is_hidden ? 'text-[#facc15]' : 'text-[#9bec00]'}`}>{test.is_hidden ? 'HIDDEN' : 'PUBLIC'}</span></p>
                          <p className="text-xs text-[#a1a1aa]">{test.description || 'No description'} · {JSON.stringify(test.input_data)}</p>
                        </div>
                        {!current.is_published && <div className="flex gap-2">
                          <button onClick={() => editTest(test)} className={`${BUTTON} bg-[#303035] text-white`}>Edit</button>
                          <button onClick={() => deleteTest(test.id)} className={`${BUTTON} border border-red-900 text-red-300`}>Delete</button>
                        </div>}
                      </div>
                    ))}
                    {tests.length === 0 && <p className="text-sm text-[#a1a1aa]">No tests yet.</p>}
                  </div>
                  {!current.is_published && <div className="space-y-3 border-t border-[#303035] pt-5">
                    <h3 className="font-bold">{editingTest === null ? 'Add a test case' : `Edit test #${editingTest}`}</h3>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <label className="space-y-1 text-sm">Python function name<input className={INPUT} placeholder="two_sum" value={testForm.property_name} onChange={(event) => setTestForm({ ...testForm, property_name: event.target.value })} /></label>
                      <label className="space-y-1 text-sm">Order<input className={INPUT} type="number" min="0" value={testForm.order} onChange={(event) => setTestForm({ ...testForm, order: Number(event.target.value) })} /></label>
                    </div>
                    <label className="block space-y-1 text-sm">Test description<input className={INPUT} placeholder="Sample test" value={testForm.description} onChange={(event) => setTestForm({ ...testForm, description: event.target.value })} /></label>
                    <label className="block space-y-1 text-sm">Input JSON object<textarea className={`${INPUT} min-h-24 font-mono`} value={testForm.input_data} onChange={(event) => setTestForm({ ...testForm, input_data: event.target.value })} /></label>
                    <label className="block space-y-1 text-sm">Expected output JSON<textarea className={`${INPUT} min-h-24 font-mono`} value={testForm.expected_output} onChange={(event) => setTestForm({ ...testForm, expected_output: event.target.value })} /></label>
                    <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={testForm.is_hidden} onChange={(event) => setTestForm({ ...testForm, is_hidden: event.target.checked })} /> Hidden grading test (not public sample)</label>
                    <div className="flex flex-wrap gap-2">
                      <button disabled={working} onClick={saveTest} className={`${BUTTON} bg-[#9bec00] text-black`}>{editingTest === null ? 'Add test' : 'Save test'}</button>
                      {editingTest !== null && <button onClick={() => { setEditingTest(null); setTestForm(EMPTY_TEST) }} className={`${BUTTON} bg-[#303035]`}>Cancel edit</button>}
                    </div>
                  </div>}
                </section>}
              </>
            ) : (
              <div className="rounded-2xl border border-dashed border-[#3b3b40] bg-[#111113] p-12 text-center">
                <h2 className="text-xl font-bold">Pick a question to manage.</h2>
                <p className="mt-2 text-sm text-[#a1a1aa]">Or create a new draft and add test cases before publishing it.</p>
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  )
}
