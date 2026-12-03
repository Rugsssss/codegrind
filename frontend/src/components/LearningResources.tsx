import { useEffect, useState } from 'react'
import { getQuestionResources, type LearningResources as Resources } from '../lib/api'

/** Popular GitHub repos for the question's topic. Optional extra: if GitHub
 *  is unavailable this just says so; nothing else on the page depends on it. */
export default function LearningResources({ questionId }: { questionId: number }) {
  const [data, setData] = useState<Resources | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    setData(null)
    setFailed(false)
    getQuestionResources(questionId)
      .then(setData)
      .catch(() => setFailed(true))
  }, [questionId])

  const unavailable = failed || (data !== null && !data.available)

  return (
    <section className="mt-8 border-t border-[#1c1c1f] pt-6">
      <h3 className="text-xs font-bold tracking-wide text-[#9bec00] uppercase">
        Learn more{data ? `: ${data.topic}` : ''}
      </h3>

      {!data && !failed && <p className="mt-3 text-sm text-[#71717a]">Loading resources…</p>}

      {unavailable && (
        <p className="mt-3 text-sm text-[#71717a]">
          Resources are unavailable right now. You can keep solving as normal.
        </p>
      )}

      {data?.available && data.resources.length === 0 && (
        <p className="mt-3 text-sm text-[#71717a]">No resources found for this topic.</p>
      )}

      {data?.stale && data.available && (
        <p className="mt-2 text-xs text-[#facc15]">GitHub is unreachable right now, so these are saved results.</p>
      )}

      {data?.available && data.resources.length > 0 && (
        <ul className="mt-3 space-y-2">
          {data.resources.map((repo) => (
            <li key={repo.url}>
              <a
                href={repo.url}
                target="_blank"
                rel="noreferrer"
                className="block rounded-xl bg-black p-3 text-sm hover:bg-[#0a0a0a]"
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="truncate font-medium text-white">{repo.name}</span>
                  <span className="shrink-0 text-xs text-[#a1a1aa]">★ {repo.stars.toLocaleString()}</span>
                </div>
                {repo.description && (
                  <p className="mt-1 line-clamp-2 text-xs text-[#a1a1aa]">{repo.description}</p>
                )}
              </a>
            </li>
          ))}
        </ul>
      )}

      <p className="mt-3 text-[10px] text-[#52525b]">via GitHub</p>
    </section>
  )
}
