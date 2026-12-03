import { useEffect, useState } from "react";
import { useToast } from "@pxlkit/ui-kit";
import { api, ApiError } from "@/api";
import { CARD, LABEL } from "./animations";

const BUTTON =
  "shrink-0 whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-bold disabled:opacity-50";
const PRIMARY = `${BUTTON} bg-[#9bec00] text-black hover:brightness-110`;
const SECONDARY = `${BUTTON} bg-[#1c1c1f] text-white hover:bg-[#27272a]`;
const DANGER = `${BUTTON} bg-[#1c1c1f] text-[#f87171] hover:bg-[#27272a]`;
const INPUT =
  "w-full rounded-full border border-[#27272a] bg-black px-4 py-2 text-sm text-white outline-none focus:border-[#9bec00]";

interface Setup {
  secret: string;
  qr_svg: string;
}

/** Profile section: turn authenticator-app (TOTP) two-step login on or off. */
export default function MfaSettings() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [setup, setSetup] = useState<Setup | null>(null);
  const [disabling, setDisabling] = useState(false);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    api<{ enabled: boolean }>("/auth/mfa/status/")
      .then((data) => setEnabled(data.enabled))
      .catch(() => setError("Could not load your security settings."));
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? (err.fieldError("code") ?? err.message)
          : "Something went wrong. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setSetup(null);
    setDisabling(false);
    setCode("");
    setPassword("");
  }

  const startSetup = () =>
    run(async () => {
      setSetup(await api<Setup>("/auth/mfa/setup/", { method: "POST" }));
    });

  const confirmSetup = () =>
    run(async () => {
      await api("/auth/mfa/enable/", { method: "POST", body: { code } });
      reset();
      setEnabled(true);
      setMessage(
        "Two-step login is on. You will need your authenticator app every time you log in.",
      );
      toast.success("Two-step login enabled");
    });

  const disable = () =>
    run(async () => {
      await api("/auth/mfa/disable/", {
        method: "POST",
        body: { password, code },
      });
      reset();
      setEnabled(false);
      setMessage("Two-step login is off.");
      toast.info("Two-step login turned off");
    });

  const codeInput = (
    <input
      className={INPUT}
      placeholder="6-digit code"
      inputMode="numeric"
      autoComplete="one-time-code"
      value={code}
      onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
    />
  );

  return (
    <section className={`${CARD} mt-6 space-y-4 text-[#f4f4f5]`}>
      <div className="flex items-center justify-between gap-4">
        <div>
          <p className={LABEL}>Account security</p>
          <h3 className="mt-1 font-bold">Two-step login (authenticator app)</h3>
          <p className="mt-1 text-sm text-[#a1a1aa]">
            After your password, also ask for a code from Google Authenticator,
            Microsoft Authenticator or a similar app.
          </p>
        </div>
        {enabled !== null && (
          <span
            className={`shrink-0 rounded-full px-3 py-1 text-xs font-bold ${
              enabled
                ? "bg-[#9bec00] text-black"
                : "bg-[#1c1c1f] text-[#a1a1aa]"
            }`}
          >
            {enabled ? "ON" : "OFF"}
          </span>
        )}
      </div>

      {message && <p className="text-sm text-[#9bec00]">{message}</p>}
      {error && <p className="text-sm text-[#f87171]">{error}</p>}

      {enabled === false && !setup && (
        <button className={PRIMARY} disabled={busy} onClick={startSetup}>
          Set up two-step login
        </button>
      )}

      {setup && (
        <div className="space-y-4">
          <ol className="list-decimal space-y-1 pl-5 text-sm text-[#a1a1aa]">
            <li>Scan this QR code with your authenticator app.</li>
            <li>Enter the 6-digit code it shows to finish.</li>
          </ol>
          {/* Server-generated SVG from the qrcode library; contains no user input. */}
          <div className="h-44 w-44 rounded-xl bg-white p-3">
            <img
              src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(setup.qr_svg)}`}
              alt="Scan this QR code with your authenticator app"
              className="h-full w-full"
            />
          </div>
          <p className="text-xs text-[#a1a1aa]">
            Can't scan? Enter this key manually:{" "}
            <code className="break-all text-white">{setup.secret}</code>
          </p>
          <div className="flex max-w-sm gap-2">
            {codeInput}
            <button
              className={PRIMARY}
              disabled={busy || code.length !== 6}
              onClick={confirmSetup}
            >
              Turn on
            </button>
          </div>
          <button className={SECONDARY} onClick={reset}>
            Cancel
          </button>
        </div>
      )}

      {enabled && !disabling && (
        <button className={DANGER} onClick={() => setDisabling(true)}>
          Turn off two-step login
        </button>
      )}

      {disabling && (
        <div className="max-w-sm space-y-2">
          <p className="text-sm text-[#a1a1aa]">
            Confirm it's you: enter your password and a current code.
          </p>
          <input
            className={INPUT}
            type="password"
            placeholder="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {codeInput}
          <div className="flex gap-2">
            <button
              className={DANGER}
              disabled={busy || !password || code.length !== 6}
              onClick={disable}
            >
              Turn off
            </button>
            <button className={SECONDARY} onClick={reset}>
              Cancel
            </button>
          </div>
        </div>
      )}

      {enabled && (
        <p className="text-xs text-[#71717a]">
          Lost your phone? Ask a CodeGrind admin to reset two-step login for
          your account.
        </p>
      )}
    </section>
  );
}
