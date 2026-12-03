import Editor, { type BeforeMount } from "@monaco-editor/react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState, type ComponentProps } from "react";
import ReactMarkdown from "react-markdown";
import { useNavigate, useParams } from "react-router-dom";
import LearningResources from "../components/LearningResources";
import Navbar from "../components/Navbar";
import {
  getQuestion,
  runCode,
  submitCode,
  type Question,
  type TestResult,
} from "../lib/api";
import { ApiError } from "../api";

export const DIFFICULTY_COLOR: Record<Question["difficulty"], string> = {
  EASY: "bg-[#9bec00] text-black",
  MEDIUM: "bg-[#facc15] text-black",
  HARD: "bg-[#f87171] text-black",
};

// Only Python is auto-graded today — Exercism's test data has no
// per-language type/signature info, so Java/C++/JS can't be reliably graded
// without adding that metadata. UI still lists them for later.
const LANGUAGES = ["python", "javascript", "java", "cpp"] as const;
const SUPPORTED_LANGUAGES = new Set<string>(["python"]);
const FILE_EXT: Record<(typeof LANGUAGES)[number], string> = {
  python: "py",
  javascript: "js",
  java: "java",
  cpp: "cpp",
};

const MARKDOWN_COMPONENTS = {
  h1: (p: ComponentProps<"h2">) => (
    <h2 className="mt-4 text-lg font-bold text-white first:mt-0" {...p} />
  ),
  h2: (p: ComponentProps<"h3">) => (
    <h3 className="mt-4 text-base font-bold text-white first:mt-0" {...p} />
  ),
  h3: (p: ComponentProps<"h4">) => (
    <h4 className="mt-3 text-sm font-bold text-white first:mt-0" {...p} />
  ),
  p: (p: ComponentProps<"p">) => (
    <p className="mt-3 leading-relaxed text-[#d4d4d8] first:mt-0" {...p} />
  ),
  strong: (p: ComponentProps<"strong">) => (
    <strong className="font-bold text-white" {...p} />
  ),
  a: (p: ComponentProps<"a">) => (
    <a
      className="text-[#9bec00] underline hover:brightness-110"
      target="_blank"
      rel="noreferrer"
      {...p}
    />
  ),
  code: (p: ComponentProps<"code">) => (
    <code
      className="rounded bg-[#1c1c1f] px-1 py-0.5 font-mono text-xs text-[#9bec00]"
      {...p}
    />
  ),
  pre: (p: ComponentProps<"pre">) => (
    <pre
      className="mt-3 overflow-x-auto rounded-xl bg-black p-4 font-mono text-xs text-[#e4e4e7]"
      {...p}
    />
  ),
  ul: (p: ComponentProps<"ul">) => (
    <ul className="mt-3 list-disc space-y-1 pl-5 text-[#d4d4d8]" {...p} />
  ),
  ol: (p: ComponentProps<"ol">) => (
    <ol className="mt-3 list-decimal space-y-1 pl-5 text-[#d4d4d8]" {...p} />
  ),
  blockquote: (p: ComponentProps<"blockquote">) => (
    <blockquote
      className="mt-3 border-l-2 border-[#1c1c1f] pl-3 text-[#a1a1aa] italic"
      {...p}
    />
  ),
};

const defineGrindTheme: BeforeMount = (monaco) => {
  monaco.editor.defineTheme("grind-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "keyword", foreground: "9bec00" },
      { token: "comment", foreground: "6b7280", fontStyle: "italic" },
      { token: "number", foreground: "f4f4f5" },
    ],
    colors: {
      "editor.background": "#000000",
      "editor.lineHighlightBackground": "#111113",
      "editorLineNumber.foreground": "#52525b",
      "editorLineNumber.activeForeground": "#9bec00",
      "editorCursor.foreground": "#9bec00",
    },
  });
};

export function TestResultRow({
  index,
  result,
  expanded,
  onToggle,
}: {
  index: number;
  result: TestResult;
  expanded: boolean;
  onToggle: () => void;
}) {
  return (
    <motion.button
      type="button"
      layout
      onClick={onToggle}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, delay: Math.min(index * 0.03, 0.3) }}
      whileHover={{ backgroundColor: "#0a0a0a" }}
      whileTap={{ scale: 0.99 }}
      className="w-full rounded-xl bg-black p-3 text-left text-sm"
    >
      <motion.div
        layout="position"
        className="flex items-center justify-between"
      >
        <p
          className={`font-medium ${result.passed ? "text-[#9bec00]" : "text-[#f87171]"}`}
        >
          Case {index + 1}: {result.passed ? "Passed" : "Failed"}
        </p>
        <div className="flex items-center gap-2 text-xs text-[#71717a]">
          {result.execution_time_ms !== null && (
            <span>{result.execution_time_ms}ms</span>
          )}
          <motion.span
            animate={{ rotate: expanded ? 180 : 0 }}
            transition={{ duration: 0.15 }}
          >
            ▼
          </motion.span>
        </div>
      </motion.div>
      <AnimatePresence initial={false}>
        {expanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.18 }}
            className="overflow-hidden"
          >
            <div className="mt-2 space-y-1 border-t border-[#1c1c1f] pt-2 font-mono text-xs text-[#a1a1aa]">
              {result.test_case.description && (
                <p className="text-[#d4d4d8]">{result.test_case.description}</p>
              )}
              {result.test_case.is_hidden ? (
                <p className="italic">
                  Hidden test case: its input and expected output aren't shown.
                </p>
              ) : (
                <>
                  <p>Input: {JSON.stringify(result.test_case.input_data)}</p>
                  <p>
                    Expected: {JSON.stringify(result.test_case.expected_output)}
                  </p>
                  <p>Got: {JSON.stringify(result.actual_output)}</p>
                </>
              )}
              {result.error_message && (
                <p className="text-[#f87171]">{result.error_message}</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.button>
  );
}
function executionErrorMessage(
  error: unknown,
  action: "run" | "submit",
): string {
  if (error instanceof ApiError && error.status === 429) {
    const limit =
      action === "run" ? "8 Run Code requests" : "4 graded submissions";

    return (
      `You've reached your limit of ${limit} for this ` +
      `24-hour window. ${error.message} ` +
      `Your code is still available in the editor.`
    );
  }

  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}

export default function Coding() {
  const { questionId } = useParams<{ questionId: string }>();
  const navigate = useNavigate();
  const [question, setQuestion] = useState<Question | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [language, setLanguage] =
    useState<(typeof LANGUAGES)[number]>("python");
  const [code, setCode] = useState("");
  const [runResults, setRunResults] = useState<TestResult[] | null>(null);
  const [busy, setBusy] = useState<"run" | "submit" | null>(null);
  // Run/submit failures (e.g. code runner down) show inline so the editor and code stay put.
  const [actionError, setActionError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());

  useEffect(() => {
    if (!questionId) return;
    getQuestion(questionId)
      .then((q) => {
        setQuestion(q);
        setCode(q.starter_code);
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load question",
        ),
      );
  }, [questionId]);

  function toggleExpanded(i: number) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  }

  async function handleRun() {
    if (!question) return;
    setBusy("run");
    setActionError(null);
    setRunResults(null);
    setExpanded(new Set());
    try {
      const results = await runCode(question.id, {
        language,
        source_code: code,
      });
      setRunResults(results);
    } catch (err) {
      setActionError(executionErrorMessage(err, "run"));
    } finally {
      setBusy(null);
    }
  }

  async function handleSubmit() {
    if (!question) return;
    setBusy("submit");
    setActionError(null);
    setRunResults(null);
    setExpanded(new Set());
    try {
      const res = await submitCode(question.id, {
        language,
        source_code: code,
      });
      navigate(`/submissions/${res.id}`);
    } catch (err) {
      setActionError(executionErrorMessage(err, "submit"));
    } finally {
      setBusy(null);
    }
  }

  if (error) {
    return (
      <div className="flex h-screen flex-col bg-black">
        <Navbar />
        <div className="p-8 text-[#f87171]">{error}</div>
      </div>
    );
  }

  if (!question) {
    return (
      <div className="flex h-screen flex-col bg-black">
        <Navbar />
        <div className="flex flex-1 items-center justify-center text-[#9bec00]">
          Loading...
        </div>
      </div>
    );
  }

  const languageSupported = SUPPORTED_LANGUAGES.has(language);
  const results = runResults;

  return (
    <div className="flex min-h-screen flex-col bg-black text-[#f4f4f5] lg:h-screen">
      <Navbar />

      <div className="grid flex-1 grid-cols-1 gap-4 p-4 sm:gap-6 sm:p-6 lg:min-h-0 lg:grid-cols-2 lg:overflow-hidden">
        <motion.div
          initial={{ opacity: 0, x: -12 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="rounded-2xl bg-[#111113] p-5 sm:p-6 lg:overflow-y-auto"
        >
          <h1 className="text-3xl font-extrabold tracking-tight text-white uppercase">
            {question.title}
          </h1>
          <div className="mt-3 flex flex-wrap gap-2">
            <span
              className={`rounded-full px-3 py-1 text-xs font-bold ${DIFFICULTY_COLOR[question.difficulty]} capitalize`}
            >
              {question.difficulty.toLowerCase()}
            </span>
            {question.topics.map((topic) => (
              <span
                key={topic}
                className="rounded-full bg-[#1c1c1f] px-3 py-1 text-xs font-medium text-white"
              >
                {topic}
              </span>
            ))}
          </div>

          {question.top_companies.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
              <span className="text-[#71717a]">Asked at</span>
              {question.top_companies.map((company) => (
                <span
                  key={company}
                  className="rounded-full border border-[#9bec00]/40 px-3 py-1 font-medium text-[#9bec00]"
                >
                  {company}
                </span>
              ))}
            </div>
          )}

          <div className="mt-6">
            <ReactMarkdown components={MARKDOWN_COMPONENTS}>
              {question.description}
            </ReactMarkdown>
          </div>

          <p className="mt-6 text-xs text-[#71717a]">
            Source:{" "}
            <a
              href={question.source_url}
              target="_blank"
              rel="noreferrer"
              className="underline hover:text-[#9bec00]"
            >
              {question.source_name}
            </a>
          </p>

          <LearningResources questionId={question.id} />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, x: 12 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="flex min-h-0 flex-col gap-4"
        >
          <div className="flex h-[60vh] min-h-0 flex-col overflow-hidden rounded-2xl bg-[#111113] lg:h-auto lg:flex-[3]">
            <div className="flex items-center justify-between border-b border-[#1c1c1f] px-4 py-3">
              <span className="font-mono text-sm text-[#a1a1aa]">
                solution.{FILE_EXT[language]}
              </span>
              <select
                className="rounded-full border-none bg-[#1c1c1f] px-3 py-1.5 text-sm font-medium text-white capitalize focus:outline-none"
                value={language}
                onChange={(e) =>
                  setLanguage(e.target.value as (typeof LANGUAGES)[number])
                }
              >
                {LANGUAGES.map((lang) => (
                  <option key={lang} value={lang}>
                    {lang}
                    {SUPPORTED_LANGUAGES.has(lang) ? "" : " (coming soon)"}
                  </option>
                ))}
              </select>
            </div>
            <div className="min-h-0 flex-1">
              <Editor
                language={language}
                theme="grind-dark"
                beforeMount={defineGrindTheme}
                value={code}
                onChange={(value) => setCode(value ?? "")}
                options={{
                  minimap: { enabled: false },
                  fontSize: 14,
                  padding: { top: 16 },
                }}
              />
            </div>
          </div>

          <div className="flex min-h-[40vh] flex-col overflow-hidden rounded-2xl bg-[#111113] p-4 lg:min-h-0 lg:flex-[2]">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold tracking-wide text-[#9bec00] uppercase">
                Test Cases
              </h3>
              <div className="flex gap-2">
                <motion.button
                  whileHover={
                    busy === null && languageSupported
                      ? { scale: 1.04 }
                      : undefined
                  }
                  whileTap={
                    busy === null && languageSupported
                      ? { scale: 0.96 }
                      : undefined
                  }
                  className="rounded-full bg-[#1c1c1f] px-4 py-2 text-sm font-medium text-white hover:bg-[#27272a] disabled:opacity-50"
                  disabled={busy !== null || !languageSupported}
                  onClick={handleRun}
                >
                  {busy === "run" ? (
                    <span className="inline-flex items-center gap-2">
                      <motion.span
                        className="h-3 w-3 rounded-full border-2 border-white/30 border-t-white"
                        animate={{ rotate: 360 }}
                        transition={{
                          duration: 0.6,
                          repeat: Infinity,
                          ease: "linear",
                        }}
                      />
                      Running…
                    </span>
                  ) : (
                    "Run Code"
                  )}
                </motion.button>
                <motion.button
                  whileHover={
                    busy === null && languageSupported
                      ? { scale: 1.04 }
                      : undefined
                  }
                  whileTap={
                    busy === null && languageSupported
                      ? { scale: 0.96 }
                      : undefined
                  }
                  className="rounded-full bg-[#9bec00] px-4 py-2 text-sm font-bold text-black hover:brightness-110 disabled:opacity-50"
                  disabled={busy !== null || !languageSupported}
                  onClick={handleSubmit}
                >
                  {busy === "submit" ? (
                    <span className="inline-flex items-center gap-2">
                      <motion.span
                        className="h-3 w-3 rounded-full border-2 border-black/30 border-t-black"
                        animate={{ rotate: 360 }}
                        transition={{
                          duration: 0.6,
                          repeat: Infinity,
                          ease: "linear",
                        }}
                      />
                      Submitting…
                    </span>
                  ) : (
                    "Submit"
                  )}
                </motion.button>
              </div>
            </div>

            <p className="mt-3 rounded-xl border border-[#27272a] bg-black px-3 py-2 text-xs text-[#a1a1aa]">
              <span className="font-bold text-[#9bec00]">
                Every attempt matters.
              </span>{" "}
              Your first 2 submissions earn full XP, then each extra one earns
              5% less (down to 50%) — needless submissions cost you XP. Use{" "}
              <span className="font-semibold text-white">Run Code</span> to test
              without using a graded attempt.{" "}
              <span className="font-semibold text-white">
                Next submit: attempt #{question.attempt_count + 1} ·{" "}
                {question.next_attempt_multiplier_percent}% XP
              </span>
            </p>

            {!languageSupported && (
              <p className="mt-3 text-sm text-[#facc15]">
                {language} isn't auto-graded yet — switch to Python to run
                against real test cases.
              </p>
            )}

            {actionError && (
              <p className="mt-3 rounded-xl border border-[#f87171]/40 bg-[#f87171]/10 p-3 text-sm text-[#f87171]">
                {actionError}
              </p>
            )}

            <div className="mt-3 min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
              {languageSupported &&
                !results &&
                question.sample_test_cases.map((tc, i) => (
                  <div key={tc.id} className="rounded-xl bg-black p-3 text-sm">
                    <p className="text-[#d4d4d8]">
                      {tc.description || `Case ${i + 1}`}
                    </p>
                    <p className="mt-1 font-mono text-xs text-[#71717a]">
                      Input {JSON.stringify(tc.input_data)} → Expected{" "}
                      {JSON.stringify(tc.expected_output)}
                    </p>
                  </div>
                ))}

              {results?.map((r, i) => (
                <TestResultRow
                  key={i}
                  index={i}
                  result={r}
                  expanded={expanded.has(i)}
                  onToggle={() => toggleExpanded(i)}
                />
              ))}
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
