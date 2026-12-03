import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { api, ApiError } from "../api";

const passwordRules = [
  { label: "8+ characters", test: (value: string) => value.length >= 8 },
  { label: "uppercase letter", test: (value: string) => /[A-Z]/.test(value) },
  { label: "lowercase letter", test: (value: string) => /[a-z]/.test(value) },
  { label: "number", test: (value: string) => /[0-9]/.test(value) },
  {
    label: "special character",
    test: (value: string) => /[^A-Za-z0-9]/.test(value),
  },
];

type Mode = "signup" | "login";

export default function Login({ mode }: { mode: Mode }) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isSignup = mode === "signup";

  const [form, setForm] = useState({
    name: "",
    username: "",
    email: "",
    password: "",
    confirmPassword: "",
  });
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  // Set once the password checks out for an account with MFA turned on.
  const [mfaStep, setMfaStep] = useState(false);
  const [code, setCode] = useState("");
  const sessionEnded = searchParams.get("expired") === "1";

  function update(field: keyof typeof form, value: string) {
    setForm({ ...form, [field]: value });
    setFieldErrors({ ...fieldErrors, [field]: "" });
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setFieldErrors({});

    if (mfaStep) {
      await verifyCode();
      return;
    }

    if (isSignup && !passwordRules.every((rule) => rule.test(form.password))) {
      setFieldErrors({ password: "Your password doesn't meet all the rules yet." });
      return;
    }

    if (isSignup && form.password !== form.confirmPassword) {
      setFieldErrors({ confirmPassword: "Passwords don't match." });
      return;
    }

    setSubmitting(true);

    try {
      if (isSignup) {
        await api("/auth/register/", {
          method: "POST",
          body: {
            name: form.name.trim(),
            username: form.username.trim().replace(/^@/, ""),
            email: form.email.trim(),
            password: form.password,
          },
        });
      }

      const result = await api<{ mfa_required?: boolean }>("/auth/login/", {
        method: "POST",
        body: {
          username: form.username.trim().replace(/^@/, ""),
          password: form.password,
        },
      });

      if (result.mfa_required) {
        setMfaStep(true);
        return;
      }

      navigate(isSignup ? "/goal-setup" : "/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        const errors: Record<string, string> = {};

        for (const field of ["name", "username", "email", "password"]) {
          const message = err.fieldError(field);
          if (message) errors[field] = message;
        }

        setFieldErrors(errors);

        if (Object.keys(errors).length === 0) {
          setError(err.message);
        }
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function verifyCode() {
    setSubmitting(true);

    try {
      await api("/auth/mfa/verify-login/", {
        method: "POST",
        body: { code: code.trim() },
      });
      navigate("/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        const codeError = err.fieldError("code");
        if (codeError) {
          setFieldErrors({ code: codeError });
        } else {
          setError(err.message);
        }
        // The 5-minute sign-in window ran out: start again from the password.
        if (err.message.includes("log in again")) {
          setMfaStep(false);
          setCode("");
        }
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      data-theme="grind"
      className="min-h-screen bg-base-100 px-6 py-8 text-base-content md:px-12"
    >
      <div className="text-2xl font-extrabold text-[var(--color-primary)]">grind//</div>

      <div className="mt-12 grid grid-cols-1 items-center gap-16 lg:mt-8 lg:grid-cols-2 lg:pl-7 lg:pr-20">
        <div>
          <h1 className="text-6xl font-extrabold leading-tight tracking-tight md:text-7xl">
            code harder.
            <br />
            get hired.
          </h1>

          <p className="mt-4 max-w-sm text-lg text-base-content/60">
            Gamified coding interview prep built for the internship grind.
          </p>

          <div className="mt-6 inline-block rounded-full bg-[var(--color-primary)] px-4 py-1.5 pr-24 text-sm font-semibold text-[var(--color-primary-content)]">
            XP • streaks • friends • company prep
          </div>
        </div>

        <form
          onSubmit={handleSubmit}
          noValidate
          className="w-full max-w-md justify-self-center rounded-3xl border border-base-300 bg-base-200 p-8 lg:justify-self-end"
        >
          <h2 className="text-3xl font-extrabold">
            {mfaStep ? "two-step check" : isSignup ? "create account" : "welcome back"}
          </h2>

          <p className="mt-1 text-sm text-base-content/60">
            {mfaStep
              ? "enter the 6-digit code from your authenticator app"
              : isSignup
                ? "start building your prep streak"
                : "log in to keep your streak alive"}
          </p>

          {sessionEnded && !mfaStep && (
            <p className="mt-4 rounded-lg border border-base-300 bg-base-100 px-3 py-2 text-sm text-base-content/80">
              Your session has ended. Please log in again.
            </p>
          )}

          {mfaStep ? (
            <div className="mt-10 space-y-6">
              <Field
                label="authentication code"
                placeholder="123456"
                value={code}
                error={fieldErrors.code}
                autoComplete="one-time-code"
                inputMode="numeric"
                onChange={(value) => {
                  setCode(value.replace(/\D/g, "").slice(0, 6));
                  setFieldErrors({});
                }}
              />
            </div>
          ) : (
          <div className="mt-10 space-y-6">
            {isSignup && (
              <Field
                label="name"
                placeholder="your name"
                value={form.name}
                error={fieldErrors.name}
                autoComplete="name"
                onChange={(value) => update("name", value)}
              />
            )}

            <Field
              label="username"
              placeholder="@username"
              value={form.username}
              error={fieldErrors.username}
              autoComplete="username"
              onChange={(value) => update("username", value)}
            />

            {isSignup && (
              <Field
                label="email"
                type="email"
                placeholder="you@email.com"
                value={form.email}
                error={fieldErrors.email}
                autoComplete="email"
                onChange={(value) => update("email", value)}
              />
            )}

            <Field
              label="password"
              type="password"
              placeholder="••••••••"
              value={form.password}
              error={fieldErrors.password}
              autoComplete={isSignup ? "new-password" : "current-password"}
              onChange={(value) => update("password", value)}
            />

            {isSignup && form.password && (
              <ul className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                {passwordRules.map((rule) => {
                  const passed = rule.test(form.password);

                  return (
                    <li
                      key={rule.label}
                      className={passed ? "text-[var(--color-primary)]" : "text-base-content/50"}
                    >
                      {passed ? "✓" : "○"} {rule.label}
                    </li>
                  );
                })}
              </ul>
            )}

            {isSignup && (
              <Field
                label="confirm password"
                type="password"
                placeholder="••••••••"
                value={form.confirmPassword}
                error={fieldErrors.confirmPassword}
                autoComplete="new-password"
                onChange={(value) => update("confirmPassword", value)}
              />
            )}
          </div>
          )}

          {error && <p className="mt-6 text-sm text-error">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="btn btn-primary mt-10 w-full font-bold"
          >
            {submitting ? (
              <span className="loading loading-spinner loading-sm" />
            ) : mfaStep ? (
              "VERIFY"
            ) : isSignup ? (
              "CREATE ACCOUNT"
            ) : (
              "LOG IN"
            )}
          </button>

          <p className="mt-6 text-sm text-base-content/60">
            {mfaStep ? (
              <button
                type="button"
                className="hover:text-[var(--color-primary)]"
                onClick={() => {
                  setMfaStep(false);
                  setCode("");
                  setError("");
                }}
              >
                ← use a different account
              </button>
            ) : isSignup ? (
              <>
                already grinding?{" "}
                <Link to="/login" className="hover:text-[var(--color-primary)]">
                  log in
                </Link>
              </>
            ) : (
              <>
                new here?{" "}
                <Link to="/signup" className="hover:text-[var(--color-primary)]">
                  create an account
                </Link>
              </>
            )}
          </p>
        </form>
      </div>
    </div>
  );
}

function Field({
  label,
  value,
  onChange,
  error,
  type = "text",
  placeholder,
  autoComplete,
  inputMode,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  type?: string;
  placeholder?: string;
  autoComplete?: string;
  inputMode?: "numeric";
}) {
  return (
    <label className="block">
      <span className="text-xs font-semibold text-base-content/60">{label}</span>

      <input
        type={type}
        value={value}
        placeholder={placeholder}
        autoComplete={autoComplete}
        inputMode={inputMode}
        onChange={(event) => onChange(event.target.value)}
        className={`input mt-2 h-12 w-full bg-base-100 ${
          error ? "input-error" : "border-base-300"
        }`}
      />

      {error && <span className="mt-1 block text-xs text-error">{error}</span>}
    </label>
  );
}
