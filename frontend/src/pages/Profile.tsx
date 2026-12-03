import {
  Code2,
  Target,
} from "lucide-react";
import { Fire, Trophy } from "@pxlkit/gamification";
import { useToast } from "@pxlkit/ui-kit";
import GameIcon from "@/components/GameIcon";

import { useEffect, useState } from "react";
import { api } from "@/api";
import Achievements from "@/components/Achievements";
import FriendsAndGroup from "@/components/FriendsAndGroup";
import { getBadges } from "@/lib/api";
import MfaSettings from "@/components/MfaSettings";
import Navbar from "@/components/Navbar";
import { useNavigate } from "react-router-dom";

interface UserProfile {
  id: number;
  username: string;
  email: string;
  target_company: string;
  experience_level: string;
  preferred_language: string;
}

interface UserProgress {
  total_xp: number;
  current_streak: number;
  longest_streak: number;
  last_solved_date: string | null;
  questions_solved: number;
  questions_attempted: number;
  total_questions: number;
}

interface Company {
  id: number;
  name: string;
}

interface OnboardingOptions {
  companies: Company[];
}

const LANGUAGE_OPTIONS = [
  { value: "python", label: "Python" },
  { value: "java", label: "Java" },
  { value: "javascript", label: "JavaScript" },
  { value: "cpp", label: "C++" },
];

export default function Profile() {
  const navigate = useNavigate();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [progress, setProgress] = useState<UserProgress | null>(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [saveMessage, setSaveMessage] = useState("");

  const [targetCompany, setTargetCompany] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState("");

  const [companies, setCompanies] = useState<Company[]>([]);
  const { toast } = useToast();
  const [badgeCount, setBadgeCount] = useState<{ earned: number; total: number } | null>(null);

  useEffect(() => {
    getBadges()
      .then((badges) => setBadgeCount({ earned: badges.filter((b) => b.earned_at).length, total: badges.length }))
      .catch(() => setBadgeCount(null));
  }, []);

  useEffect(() => {
    api<UserProfile>("/auth/me/")
      .then((userData) => {
        setUser(userData);

        setTargetCompany(
          userData.target_company ?? ""
        );

        setExperienceLevel(
          userData.experience_level ?? ""
        );

        setPreferredLanguage(
          userData.preferred_language ?? ""
        );
      })
      .catch(() => {
        setLoadError("Couldn't load your profile. Please refresh the page.");
      });

    api<UserProgress>("/progress/me/")
      .then((progressData) => {
        setProgress(progressData);
      })
      .catch(() => {
        setLoadError("Couldn't load your progress. Please refresh the page.");
      });

    api<OnboardingOptions>(
      "/auth/onboarding-options/"
    )
      .then((optionsData) => {
        setCompanies(
          optionsData.companies
        );
      })
      .catch(() => {
        setLoadError("Couldn't load the company list, so saving may fail. Please refresh the page.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  async function handleSave() {
    try {
      setSaving(true);
      setSaveMessage("");

      const updatedUser = await api<UserProfile>(
        "/auth/me/",
        {
          method: "PATCH",
          body: {
            target_company: targetCompany,
            experience_level:
              experienceLevel,
            preferred_language:
              preferredLanguage,
          },
        },
      );

      setUser(updatedUser);

      setSaveMessage("Profile updated successfully.");
      toast.success("Profile saved", "Your prep preferences were updated.");
    } catch (error) {
      if (error instanceof Error) {
        setLoadError(error.message);
      } else {
        setLoadError("Failed to update profile.");
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleLogout() {
    try {
      await api("/auth/logout/", {
        method: "POST",
      });

      navigate("/login");
    } catch {
      setLoadError("Couldn't log out. Please try again.");
    }
  }

  if (loading) {
  return (
      <div className="p-8">
        Loading profile...
      </div>
    );
  }

  return (
    <div data-theme="grind" className="min-h-screen bg-base-100 text-base-content">
      <Navbar />
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-8 sm:py-10">
        <h1 className="text-5xl font-bold">
          profile.
        </h1>
        <p className="mt-2 text-base-content/60">
          Track your coding journey.
        </p>

        <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* User Card */}
          <div className="card bg-base-200 border border-base-300">
            <div className="card-body">
              
              <div className="avatar placeholder">
                <div className="bg-secondary text-primary-content flex h-20 w-20 items-center justify-center rounded-full">
                  <span className="text-3xl font-bold">
                    {user?.username?.charAt(0).toUpperCase()}
                  </span>
                </div>
              </div>
              

              <h2 className="mt-3 text-2xl font-bold">{user?.username}</h2>
              <div className="mt-4">
                <progress
                  className="progress progress-primary w-full"
                  value={progress?.questions_solved ?? 0}
                  max={progress?.total_questions ?? 1}
                />

                <p className="mt-2 text-sm text-base-content/60">
                  {progress?.questions_solved ?? 0} /{" "}
                  {progress?.total_questions ?? 0}
                  {" "}questions completed
                </p>
              </div>

              <p className="text-base-content/60">
                {progress?.questions_solved ?? 0} questions solved
              </p>

              <div className="mt-4 space-y-3">
                <div>
                  <p className="text-sm text-base-content/60">
                    Experience Level
                  </p>

                  <span className="badge badge-primary mt-1 px-4">
                    {user?.experience_level || "Not Set"}
                  </span>
                </div>

                <div>
                  <p className="text-sm text-base-content/60">
                    Target Company
                  </p>

                  <p className="font-medium">
                    {user?.target_company || "Not Set"}
                  </p>
                </div>

                <div>
                  <p className="text-sm text-base-content/60">
                    Preferred Language
                  </p>

                  <p className="font-medium">
                    {user?.preferred_language || "Not Set"}
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Stats */}
          <div className="lg:col-span-2 grid grid-cols-1 gap-4 md:grid-cols-2">
            <StatCard
              icon={<Code2 size={20} />}
              title="Questions Solved"
              value={String(progress?.questions_solved ?? 0)}
            />

            <StatCard
              icon={<GameIcon icon={Fire} color={(progress?.current_streak ?? 0) > 0 ? "gold" : "muted"} size={20} />}
              title="Current Streak"
              value={`${progress?.current_streak ?? 0} Days`}
            />

            <StatCard
              icon={<Target size={20} />}
              title="XP Earned"
              value={String(progress?.total_xp ?? 0)}
            />

            <StatCard
              icon={<GameIcon icon={Trophy} color={badgeCount?.earned ? "gold" : "muted"} size={20} />}
              title="Badges"
              value={badgeCount ? `${badgeCount.earned} / ${badgeCount.total}` : "–"}
            />
          </div>
        </div>

        {/* Achievements */}
        <div className="card bg-base-200 border border-base-300 mt-6">
          <div className="card-body">
            <h2 className="card-title">
              progress summary
            </h2>

            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-box bg-base-300 p-4">
                <p className="text-xs uppercase text-base-content/60">
                  Attempted
                </p>

                <p className="mt-2 text-3xl font-bold">
                  {progress?.questions_attempted ?? 0}
                </p>
              </div>

              <div className="rounded-box bg-base-300 p-4">
                <p className="text-xs uppercase text-base-content/60">
                  Solved
                </p>

                <p className="mt-2 text-3xl font-bold">
                  {progress?.questions_solved ?? 0}
                </p>
              </div>

              <div className="rounded-box bg-base-300 p-4">
                <p className="text-xs uppercase text-base-content/60">
                  Current Streak
                </p>

                <p className="mt-2 text-3xl font-bold text-base-content/60">
                  {progress?.current_streak ?? 0}
                </p>
              </div>

              <div className="rounded-box bg-base-300 p-4">
                <p className="text-xs uppercase text-base-content/60">
                  Longest Streak
                </p>

                <p className="mt-2 text-3xl font-bold">
                  {progress?.longest_streak ?? 0}
                </p>
              </div>
            </div>

            <div className="mt-6">
              <div className="flex justify-between text-sm text-base-content/60">
                <span>Question Completion</span>

                <span>
                  {progress?.questions_solved ?? 0}/
                  {progress?.total_questions ?? 0}
                </span>
              </div>

              <progress
                className="progress progress-primary mt-2 w-full"
                value={progress?.questions_solved ?? 0}
                max={progress?.total_questions ?? 1}
              />
            </div>
          </div>
        </div>

        <Achievements />

        <FriendsAndGroup />

        <MfaSettings />

        {/* Account Settings */}
        <div className="card bg-base-200 border border-base-300 mt-6">
          <div className="card-body">
            <h2 className="card-title">
              account settings
            </h2>

            <div className="grid grid-cols-1 gap-4 mt-4">
                <select
                    className="select select-bordered w-full"
                    value={targetCompany}
                    onChange={(e) =>
                      setTargetCompany(e.target.value)
                    }
                  >
                    {companies.map((company) => (
                      <option
                        key={company.id}
                        value={company.name}
                      >
                        {company.name}
                      </option>
                    ))}
                </select>

                <select
                  className="select select-bordered"
                  value={experienceLevel}
                  onChange={(e) =>
                  setExperienceLevel(e.target.value)
                  }
                  >
                  <option value="STUDENT">Student</option>
                  <option value="ENTRY">Entry Level</option>
                  <option value="MID">Mid Level</option>
                  <option value="SENIOR">Senior</option>
                </select>

                <select
                  className="select select-bordered"
                  value={preferredLanguage}
                  onChange={(e) =>
                    setPreferredLanguage(e.target.value)
                  }
                >
                  {LANGUAGE_OPTIONS.map((language) => (
                    <option
                      key={language.value}
                      value={language.value}
                    >
                      {language.label}
                    </option>
                  ))}
                </select>

              {loadError && (
                <div className="alert">
                  {loadError}
                </div>
              )}

              {saveMessage && (
                <div className="alert">
                  {saveMessage}
                </div>
              )}

              <button className="btn btn-primary w-fit" onClick={handleSave} disabled={saving}>
                {saving ? "Saving..." : "Save Changes"}
              </button>
              <button
                className="btn btn-error w-fit"
                onClick={handleLogout}
                >
                Logout
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function StatCard({
  title,
  value,
  icon,
}: {
  title: string;
  value: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="card bg-base-200 border border-base-300">
      <div className="card-body justify-between">
        <div className="flex justify-between">
          {icon}

          <span className="text-base-content/60 text-sm">
            {title}
          </span>
        </div>

        {/* Pinned to the bottom so tall cards read as full, not top-heavy. */}
        <div className="text-5xl font-black">
          {value}
        </div>
      </div>
    </div>
  );
}