import { motion } from "motion/react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import AddFriend from "../components/AddFriend";
import DailyChallengeCard from "../components/DailyChallengeCard";
import DashboardStats from "../components/DashboardStats";
import GroupLeaderboard from "../components/GroupLeaderboard";
import LevelProgress from "../components/LevelProgress";
import Navbar from "../components/Navbar";
import { getMyProgress, type UserProgress } from "../lib/api";

interface CurrentUser {
  username: string;
  target_company: string;
  experience_level: string;
  preferred_language: string;
}

interface Question {
  id: number;
  title: string;
  difficulty: "EASY" | "MEDIUM" | "HARD";
  topics: string[];
  is_solved: boolean;
}

const EXPERIENCE_LABELS: Record<string, string> = {
  STUDENT: "student",
  ENTRY: "entry level",
  MID: "mid level",
  SENIOR: "senior",
};

const XP_BY_DIFFICULTY: Record<Question["difficulty"], number> = {
  EASY: 50,
  MEDIUM: 100,
  HARD: 150,
};

const DIFFICULTY_LABEL: Record<Question["difficulty"], string> = {
  EASY: "Easy",
  MEDIUM: "Medium",
  HARD: "Hard",
};

const DIFFICULTY_BADGE: Record<Question["difficulty"], string> = {
  EASY: "bg-base-300 text-base-content",
  MEDIUM: "bg-[#9bec00] text-black",
  HARD: "bg-error text-error-content",
};

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "good morning";
  if (hour < 18) return "good afternoon";
  return "good evening";
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [questions, setQuestions] = useState<Question[] | null>(null);
  const [progress, setProgress] = useState<UserProgress | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("All");
  const [addingFriend, setAddingFriend] = useState(false);

  useEffect(() => {
    api<CurrentUser>("/auth/me/")
      .then(setUser)
      .catch(() => setError("Could not load your profile."));
    getMyProgress()
      .then(setProgress)
      .catch(() => setError("Could not load your progress."));
  }, []);

  useEffect(() => {
    if (!user) return;

    const path = user.target_company ? "/questions/recommendations/" : "/questions/";

    api<Question[]>(path)
      .then(setQuestions)
      .catch((err) => {
        // No target company set yet (GoalSetup doesn't persist it today) —
        // fall back to the general catalog instead of a dead end.
        if (err instanceof ApiError) {
          api<Question[]>("/questions/").then(setQuestions).catch(() => setError("Could not load questions."));
        }
      });
  }, [user]);

  const filters = useMemo(() => {
    if (!questions) return ["All"];
    const topics = new Set<string>();
    const difficulties = new Set<string>();
    questions.forEach((q) => {
      q.topics.forEach((t) => topics.add(t));
      difficulties.add(DIFFICULTY_LABEL[q.difficulty]);
    });
    return ["All", ...topics, ...difficulties];
  }, [questions]);

  const filtered = useMemo(() => {
    if (!questions) return [];
    if (filter === "All") return questions;
    return questions.filter(
      (q) => q.topics.includes(filter) || DIFFICULTY_LABEL[q.difficulty] === filter,
    );
  }, [questions, filter]);

  const experienceLabel = user?.experience_level ? EXPERIENCE_LABELS[user.experience_level] : "";
  const subtitle = [
    user?.target_company ? `${user.target_company} internship prep` : "general practice",
    experienceLabel,
    user?.preferred_language,
  ]
    .filter(Boolean)
    .join(" • ");

  return (
    <div data-theme="grind" className="min-h-screen bg-base-100 text-base-content">
      <Navbar />
      <div className="mx-auto max-w-7xl p-4 sm:p-8">
      <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-4xl font-extrabold lowercase">
          {greeting()}, {user?.username ?? "…"}.
        </h1>
        <p className="mt-2 text-base-content/60">{subtitle || " "}</p>
      </motion.div>

      {error && <p className="mt-4 text-error">{error}</p>}

      <DailyChallengeCard />

      {progress && <DashboardStats progress={progress} />}

      <section className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <motion.div
          initial={{ opacity: 0, x: -16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="card border border-base-300 bg-base-200"
        >
          <div className="card-body">
            <p className="grow-0 text-xs font-bold tracking-wide text-[#9bec00] uppercase">Your Progress</p>

            {progress ? (
              <>
                <div className="mt-4">
                  <LevelProgress level={progress.level} />
                </div>
                {progress.company_readiness ? (
                  // Divider + same label / bar style as the level section above, so the
                  // two halves of the card read as one evenly spaced block.
                  <div className="mt-auto border-t border-[#1c1c1f] pt-5">
                    <div className="mt-1 flex items-center justify-between">
                      <span className="text-xs font-bold tracking-wide text-[#a1a1aa] uppercase">
                        {progress.company_readiness.company} readiness
                      </span>
                      <span className="text-sm font-bold text-[#facc15]">{progress.company_readiness.percent}%</span>
                    </div>
                    <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-[#1c1c1f]">
                      <motion.div
                        className="h-full rounded-full bg-[#facc15]"
                        initial={{ width: 0 }}
                        animate={{ width: `${progress.company_readiness.percent}%` }}
                        transition={{ duration: 0.9, delay: 0.3, ease: "easeOut" }}
                      />
                    </div>
                    {progress.company_readiness.focus_topics.length > 0 && (
                      <p className="mt-2 text-xs text-[#71717a]">
                        focus next: <span className="text-[#a1a1aa]">{progress.company_readiness.focus_topics.join(", ")}</span>
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="mt-auto grow-0 pt-3 text-sm text-base-content/60 uppercase">
                    {user?.target_company ? `${user.target_company} prep` : "general practice"}
                  </p>
                )}
              </>
            ) : (
              <p className="mt-2 text-base-content/60">Loading progress...</p>
            )}

          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, x: 16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="card border border-base-300 bg-base-200"
        >
          <div className="card-body">
            <p className="grow-0 text-xs font-bold tracking-wide text-[#9bec00] uppercase">Group Leaderboard</p>

            <div className="mt-3">
              <GroupLeaderboard />
            </div>

            <motion.button
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.97 }}
              onClick={() => setAddingFriend((open) => !open)}
              className="btn btn-sm mt-auto rounded-full"
            >
              {addingFriend ? "Close" : "+ Add Friend"}
            </motion.button>
            {addingFriend && (
              <div className="mt-3">
                <AddFriend />
              </div>
            )}
          </div>
        </motion.div>
      </section>

      <section className="mt-8">
        <h2 className="text-2xl font-extrabold lowercase">
          recommended for {user?.target_company ? user.target_company.toLowerCase() : "you"}
        </h2>

        <div className="mt-4 flex flex-wrap gap-2">
          {filters.map((f) => (
            <motion.button
              key={f}
              onClick={() => setFilter(f)}
              whileTap={{ scale: 0.94 }}
              className={`relative rounded-full px-4 py-1.5 text-sm font-medium ${
                filter === f ? "text-black" : "bg-base-300 text-base-content hover:bg-base-300/70"
              }`}
            >
              {filter === f && (
                <motion.span
                  layoutId="filter-pill-bg"
                  className="absolute inset-0 rounded-full bg-[#9bec00]"
                  transition={{ type: "spring", stiffness: 500, damping: 35 }}
                />
              )}
              <span className="relative z-10">{f}</span>
            </motion.button>
          ))}
        </div>

        <div className="card mt-4 border border-base-300 bg-base-200">
          <div className="divide-y divide-base-300">
            {questions === null && <p className="p-6 text-base-content/60">Loading questions...</p>}

            {questions !== null && filtered.length === 0 && (
              <p className="p-6 text-base-content/60">No questions match this filter.</p>
            )}

            {filtered.map((q, index) => (
              <motion.button
                key={q.id}
                onClick={() => navigate(`/coding/${q.id}`)}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25, delay: Math.min(index * 0.04, 0.4) }}
                whileHover={{ x: 4, backgroundColor: "rgba(155, 236, 0, 0.08)" }}
                whileTap={{ scale: 0.995 }}
                className="flex w-full items-center gap-3 px-4 py-4 text-left sm:gap-4 sm:px-6"
              >
                {/* Solved indicator: always empty for now. is_solved is real
                    (checks for a PASSED submission) but there's no proper
                    "mark as solved" flow yet, so wiring it in would surface
                    test-account data as if it were a live feature. */}
                <span className="h-4 w-4 shrink-0 rounded-full border-2 border-base-content/30" />
                <span className="min-w-0 flex-1 font-semibold">{q.title}</span>
                <span className="hidden text-sm text-base-content/60 sm:block">
                  {q.topics[0] ?? " "}
                </span>
                <span className={`rounded-full px-3 py-1 text-xs font-bold ${DIFFICULTY_BADGE[q.difficulty]}`}>
                  {DIFFICULTY_LABEL[q.difficulty]}
                </span>
                <span className="shrink-0 text-right font-bold whitespace-nowrap text-[#9bec00]">{XP_BY_DIFFICULTY[q.difficulty]} XP</span>
              </motion.button>
            ))}
          </div>
        </div>
      </section>
      </div>
    </div>
  );
}
