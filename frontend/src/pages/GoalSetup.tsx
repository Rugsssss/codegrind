import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";

interface Option {
  value: string;
  label: string;
}

interface OnboardingOptions {
  companies: { id: number; name: string }[];
  experience_levels: Option[];
  preferred_languages: Option[];
}

export default function GoalSetup() {
  const navigate = useNavigate();
  const [options, setOptions] = useState<OnboardingOptions | null>(null);
  const [selectedCompany, setSelectedCompany] = useState("");
  const [selectedExperience, setSelectedExperience] = useState("");
  const [selectedLanguage, setSelectedLanguage] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api<OnboardingOptions>("/auth/onboarding-options/")
      .then((data) => {
        setOptions(data);
        setSelectedCompany(data.companies[0]?.name ?? "");
        setSelectedExperience(data.experience_levels[0]?.value ?? "");
        setSelectedLanguage(data.preferred_languages[0]?.value ?? "");
      })
      .catch(() => setError("Could not load onboarding options."));
  }, []);

  async function handleSubmit() {
    setSubmitting(true);
    setError("");

    try {
      await api("/auth/me/", {
        method: "PATCH",
        body: {
          target_company: selectedCompany,
          experience_level: selectedExperience,
          preferred_language: selectedLanguage,
        },
      });

      navigate("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      data-theme="grind"
      className="min-h-screen bg-base-100 px-6 py-8 text-base-content md:px-12 lg:px-16"
    >
      <div className="mx-auto max-w-6xl">
        {/* Logo */}
        <div className="text-2xl font-extrabold text-[#9bec00]">
          grind//
        </div>

        {/* Heading */}
        <div className="mt-14">
          <h1 className="text-4xl font-extrabold md:text-5xl">
            set your target.
          </h1>

          <p className="mt-2 text-sm text-base-content/60">
            We'll shape your question feed around this.
          </p>
        </div>

        {!options && !error && <p className="mt-12 text-base-content/60">Loading...</p>}

        {options && (
          <div className="mt-12 max-w-2xl space-y-10">
            {/* Target Company */}
            <section>
              <p className="mb-4 text-xs font-semibold text-[#9bec00]">
                01 target company
              </p>

              <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
                {options.companies.map((company) => (
                  <OptionButton
                    key={company.id}
                    label={company.name}
                    selected={selectedCompany === company.name}
                    onClick={() => setSelectedCompany(company.name)}
                  />
                ))}
              </div>
            </section>

            {/* Experience Level */}
            <section>
              <p className="mb-4 text-xs font-semibold text-[#9bec00]">
                02 experience level
              </p>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {options.experience_levels.map((level) => (
                  <OptionButton
                    key={level.value}
                    label={level.label}
                    selected={selectedExperience === level.value}
                    onClick={() => setSelectedExperience(level.value)}
                  />
                ))}
              </div>
            </section>

            {/* Preferred Language */}
            <section>
              <p className="mb-4 text-xs font-semibold text-[#9bec00]">
                03 preferred language
              </p>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {options.preferred_languages.map((language) => (
                  <OptionButton
                    key={language.value}
                    label={language.label}
                    selected={selectedLanguage === language.value}
                    onClick={() => setSelectedLanguage(language.value)}
                  />
                ))}
              </div>
            </section>
          </div>
        )}

        {error && <p className="mt-6 text-sm text-error">{error}</p>}

        {/* Build Feed Button */}
        {options && (
          <div className="mt-14 flex justify-end">
            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmit}
              className="btn btn-primary min-w-48"
            >
              {submitting ? <span className="loading loading-spinner loading-sm" /> : "BUILD MY FEED →"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function OptionButton({
  label,
  selected,
  onClick,
}: {
  label: string;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`btn justify-start border ${
        selected
          ? "btn-primary border-[#9bec00]"
          : "border-base-300 bg-base-200 text-base-content hover:bg-base-300"
      }`}
    >
      {label}
    </button>
  );
}
