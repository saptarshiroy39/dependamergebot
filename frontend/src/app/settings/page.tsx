"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { z } from "zod";

const unit = (max: number) =>
  z
    .string()
    .regex(/^\d{1,2}$/)
    .transform(Number)
    .pipe(z.number().int().min(0).max(max));
const schema = z.object({
  repo_id: z.number().int().positive(),
  days: unit(99),
  hours: unit(23),
  minutes: unit(59),
  seconds: unit(59),
  method: z.enum(["squash", "merge", "rebase"]),
  enabled: z.boolean(),
});

type Method = "squash" | "merge" | "rebase";
type Repo = {
  repo_id: number;
  repo_full_name: string;
  days: number;
  hours: number;
  minutes: number;
  seconds: number;
  method: Method;
  enabled: boolean;
};

const BOXES = [
  { key: "days", unit: "DD", label: "Days (00-99)" },
  { key: "hours", unit: "HH", label: "Hours (00-23)" },
  { key: "minutes", unit: "MM", label: "Minutes (00-59)" },
  { key: "seconds", unit: "SS", label: "Seconds (00-59)" },
] as const;

const pad = (n: number) => String(n).padStart(2, "0");
const labelCls =
  "mb-1.5 block font-sans text-[0.7rem] font-semibold tracking-widest text-muted-foreground";
const fieldCls =
  "select-field min-h-[44px] w-full rounded-lg border border-border bg-muted/75 px-3 text-[max(1rem,0.875rem)] text-foreground focus:border-primary focus:outline-none";

export default function SettingsPage() {
  const [repos, setRepos] = useState<Repo[]>([]);
  const [csrf, setCsrf] = useState("");
  const [current, setCurrent] = useState<Repo | null>(null);
  const [otp, setOtp] = useState(["03", "00", "00", "00"]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(
    null,
  );
  const refs = useRef<Array<HTMLInputElement | null>>([]);

  const selectRepo = (r: Repo) => {
    setCurrent(r);
    setOtp([pad(r.days), pad(r.hours), pad(r.minutes), pad(r.seconds)]);
    setNotice(null);
  };

  useEffect(() => {
    fetch("/api/repos", { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok)
          throw new Error(
            (await res.json().catch(() => null))?.detail ||
              "Sign in via GitHub App setup.",
          );
        return res.json();
      })
      .then((d: { csrf: string; repos: Repo[] }) => {
        setCsrf(d.csrf);
        setRepos(d.repos);
        if (d.repos[0]) selectRepo(d.repos[0]);
      })
      .catch((e: Error) => setNotice({ ok: false, text: e.message }))
      .finally(() => setLoading(false));
  }, []);

  const onOtpChange = (i: number, val: string) => {
    const clean = val.replace(/\D/g, "").slice(0, 2);
    setOtp((p) => p.map((x, idx) => (idx === i ? clean : x)));
    if (clean.length === 2) refs.current[i + 1]?.focus();
  };

  const onOtpPaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    const parts = e.clipboardData.getData("text").match(/\d{1,2}/g);
    if (parts?.length !== 4) return;
    e.preventDefault();
    setOtp(parts.map((p) => p.padStart(2, "0").slice(0, 2)));
    refs.current[3]?.focus();
  };

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!current) return;
    const parsed = schema.safeParse({
      repo_id: current.repo_id,
      days: otp[0],
      hours: otp[1],
      minutes: otp[2],
      seconds: otp[3],
      method: current.method,
      enabled: current.enabled,
    });
    if (!parsed.success) {
      setNotice({
        ok: false,
        text: "Use DD (00-99), HH (00-23), MM (00-59), SS (00-59).",
      });
      return;
    }
    setSaving(true);
    setNotice(null);
    try {
      const res = await fetch("/api/save", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify(parsed.data),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || "Could not save settings.");
      const updated = { ...current, ...parsed.data };
      setCurrent(updated);
      setRepos((p) =>
        p.map((r) => (r.repo_id === updated.repo_id ? updated : r)),
      );
      setOtp([
        pad(parsed.data.days),
        pad(parsed.data.hours),
        pad(parsed.data.minutes),
        pad(parsed.data.seconds),
      ]);
      setNotice({ ok: true, text: `Saved ${data.repo_full_name}.` });
    } catch (err) {
      setNotice({
        ok: false,
        text: err instanceof Error ? err.message : "Could not save settings.",
      });
    } finally {
      setSaving(false);
    }
  };

  const anyEnabled = repos.some((r) => r.enabled);

  const onToggleAll = async () => {
    const next = !anyEnabled;
    setSaving(true);
    setNotice(null);
    try {
      const res = await fetch("/api/toggle-all", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ enabled: next }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok)
        throw new Error(data.detail || "Could not update repositories.");
      setRepos((p) => p.map((r) => ({ ...r, enabled: next })));
      setCurrent((c) => (c ? { ...c, enabled: next } : c));
      setNotice({
        ok: true,
        text: `Turned ${next ? "on" : "off"} all repositories.`,
      });
    } catch (err) {
      setNotice({
        ok: false,
        text:
          err instanceof Error ? err.message : "Could not update repositories.",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="mb-5 flex flex-col items-center gap-2.5 border-b border-dotted border-[#2f2c24] pb-3 text-center">
        <Image
          src="/dependamergebot.svg"
          alt="dependamergebot logo"
          width={72}
          height={72}
          priority
        />
        <h1 className="font-heading text-[2rem] leading-tight tracking-tight">
          dependamergebot[bot]
        </h1>
      </div>

      {loading ? (
        <p className="text-[0.85rem] text-muted-foreground">
          Loading repositories...
        </p>
      ) : !current ? (
        <div className="space-y-4">
          <p className="text-[0.85rem] text-destructive" role="alert">
            {notice?.text || "No repositories found."}
          </p>
          <Link
            href="/"
            className="inline-flex min-h-[44px] w-full items-center justify-center rounded-full bg-primary text-[0.85rem] font-semibold text-primary-foreground transition-colors hover:bg-[#8d57ec]"
          >
            Back to Home
          </Link>
        </div>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label htmlFor="repo" className={labelCls}>
              REPOSITORY
            </label>
            <select
              id="repo"
              value={current.repo_id}
              onChange={(e) =>
                selectRepo(
                  repos.find((r) => r.repo_id === Number(e.target.value))!,
                )
              }
              className={fieldCls}
            >
              {repos.map((r) => (
                <option key={r.repo_id} value={r.repo_id}>
                  {r.repo_full_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="days" className={`${labelCls} mb-2`}>
              AUTO-MERGE AFTER
            </label>
            <div
              className="grid grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr] items-end gap-1.5"
              role="group"
              aria-label="Delay in DD-HH-MM-SS"
            >
              {BOXES.map((b, i) => (
                <div key={b.key} className="contents">
                  {i > 0 && (
                    <span
                      aria-hidden="true"
                      className="flex h-[52px] select-none items-center font-bold text-muted-foreground"
                    >
                      -
                    </span>
                  )}
                  <div className="flex flex-col items-center gap-1">
                    <span className="text-[0.62rem] font-bold tracking-widest text-muted-foreground">
                      {b.unit}
                    </span>
                    <input
                      ref={(el) => {
                        refs.current[i] = el;
                      }}
                      id={b.key}
                      type="text"
                      inputMode="numeric"
                      maxLength={2}
                      required
                      aria-label={b.label}
                      value={otp[i]}
                      onChange={(e) => onOtpChange(i, e.target.value)}
                      onKeyDown={(e) =>
                        e.key === "Backspace" &&
                        !otp[i] &&
                        refs.current[i - 1]?.focus()
                      }
                      onPaste={onOtpPaste}
                      className="min-h-[52px] w-full rounded-lg border border-border bg-muted/75 px-1 text-center text-[1.1rem] font-semibold tracking-wider text-foreground focus:border-primary focus:outline-none"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-[1fr_auto] items-end gap-4">
            <div>
              <label htmlFor="method" className={labelCls}>
                MERGE METHOD
              </label>
              <select
                id="method"
                value={current.method}
                onChange={(e) =>
                  setCurrent({ ...current, method: e.target.value as Method })
                }
                className={fieldCls}
              >
                <option value="squash">Squash</option>
                <option value="merge">Merge Commit</option>
                <option value="rebase">Rebase</option>
              </select>
            </div>

            <div className="flex flex-col items-center">
              <span className={labelCls}>ENABLED</span>
              <label
                htmlFor="enabled"
                className="relative inline-flex h-[44px] cursor-pointer items-center"
              >
                <input
                  id="enabled"
                  type="checkbox"
                  role="switch"
                  checked={current.enabled}
                  onChange={(e) =>
                    setCurrent({ ...current, enabled: e.target.checked })
                  }
                  className="peer sr-only"
                />
                <span className="h-7 w-12 rounded-full border border-border bg-muted transition-colors peer-checked:border-primary peer-checked:bg-primary peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-primary" />
                <span className="pointer-events-none absolute left-1 size-5 rounded-full bg-muted-foreground transition-transform peer-checked:translate-x-5 peer-checked:bg-primary-foreground" />
              </label>
            </div>
          </div>

          {notice && (
            <p
              role={notice.ok ? "status" : "alert"}
              className={`text-[0.8rem] ${notice.ok ? "text-[#a57af0]" : "text-destructive"}`}
            >
              {notice.text}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="inline-flex min-h-[44px] w-full cursor-pointer items-center justify-center rounded-full bg-primary text-[0.85rem] font-semibold text-primary-foreground transition-colors hover:bg-[#8d57ec] disabled:opacity-60"
          >
            {saving ? "Saving..." : "Save Settings"}
          </button>

          <button
            type="button"
            disabled={saving}
            onClick={onToggleAll}
            className="inline-flex min-h-[40px] w-full cursor-pointer items-center justify-center rounded-full border border-border bg-muted/60 text-[0.8rem] font-medium text-muted-foreground transition-colors hover:border-primary hover:text-foreground disabled:opacity-60"
          >
            {anyEnabled ? "Turn off all" : "Turn on all"}
          </button>
        </form>
      )}
      <p className="mt-3.5 text-center text-[0.72rem] text-muted-foreground">
        Runs Daily at 00:00 UTC.
      </p>
    </>
  );
}
