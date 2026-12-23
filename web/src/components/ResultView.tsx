import { CheckCircle2, Copy, TriangleAlert } from "lucide-react";
import { useState } from "react";
import type { ActionResult } from "../types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

type JobOutcome = {
  job_id?: string | null;
  workspace?: string;
  repository?: string;
  status?: string;
  finished?: boolean;
  status_message?: string;
  time_started?: string | null;
  time_finished?: string | null;
  errors?: string[];
  warnings?: string[];
  log_summary?: string;
  source_name?: string;
};

function isJobOutcome(value: unknown): value is JobOutcome {
  return isRecord(value) && typeof value.status === "string";
}

function scheduleOutcome(data: unknown): { testId?: string; jobs: Array<{ label: string; job: JobOutcome }> } | null {
  if (!isRecord(data)) return null;
  const jobs: Array<{ label: string; job: JobOutcome }> = [];
  if (isJobOutcome(data.main_job)) {
    jobs.push({ label: "Main workspace", job: data.main_job });
  }
  if (isJobOutcome(data.receiver_job)) {
    jobs.push({ label: "Receiver workspace", job: data.receiver_job });
  }
  if (Array.isArray(data.jobs)) {
    for (const job of data.jobs) {
      if (!isJobOutcome(job)) continue;
      jobs.push({ label: job.workspace || "Workspace", job });
    }
  }
  if (jobs.length === 0) return null;
  return {
    testId: typeof data.test_id === "string" ? data.test_id : undefined,
    jobs,
  };
}

function statusTone(job: JobOutcome): "good" | "bad" | "wait" {
  const status = (job.status || "").toLowerCase();
  if (job.finished && status === "success") return "good";
  if (!job.finished || status === "not_found") return "wait";
  return "bad";
}

function asRows(data: unknown): Array<Record<string, unknown>> | null {
  if (!isRecord(data)) return null;
  for (const key of ["connections", "paths", "parameters", "repositories", "workbenches", "matches", "files"]) {
    const value = data[key];
    if (Array.isArray(value) && value.every(isRecord)) return value;
  }
  return null;
}

export default function ResultView({ result }: { result: ActionResult }) {
  const [copied, setCopied] = useState(false);
  const rows = asRows(result.data);
  const schedule = scheduleOutcome(result.data);

  async function copyJson() {
    await navigator.clipboard.writeText(JSON.stringify(result.data ?? result, null, 2));
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div
      className={`rounded-2xl border p-4 ${
        result.ok
          ? "border-emerald-200 bg-emerald-50/70"
          : "border-rose-200 bg-rose-50/80"
      }`}
    >
      <div className="flex items-start gap-3">
        {result.ok ? (
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
        ) : (
          <TriangleAlert className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-slate-900">{result.summary}</p>
          {result.hint ? (
            <p className="mt-1 text-sm text-slate-600">{result.hint}</p>
          ) : null}
          {result.http_status ? (
            <p className="mt-1 font-mono text-xs text-slate-500">HTTP {result.http_status}</p>
          ) : null}
        </div>
        <button
          type="button"
          onClick={() => void copyJson()}
          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-slate-600 hover:bg-white/80"
        >
          <Copy className="h-3.5 w-3.5" />
          {copied ? "Copied" : "Copy"}
        </button>
      </div>

      {schedule ? <ScheduleResult testId={schedule.testId} jobs={schedule.jobs} /> : null}

      {rows && rows.length > 0 ? (
        <div className="mt-3 overflow-hidden rounded-xl border border-white/80 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                {Object.keys(rows[0]).slice(0, 5).map((key) => (
                  <th key={key} className="px-3 py-2 font-medium">
                    {key}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, 40).map((row, index) => (
                <tr key={index} className="border-t border-slate-100">
                  {Object.keys(rows[0]).slice(0, 5).map((key) => (
                    <td key={key} className="max-w-[12rem] truncate px-3 py-2 text-slate-700">
                      {formatCell(row[key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {result.data != null && !schedule ? (
        <pre className="mt-3 max-h-72 overflow-auto rounded-xl bg-slate-900 p-3 font-mono text-[11px] leading-5 text-slate-100">
          {JSON.stringify(result.data, null, 2)}
        </pre>
      ) : null}
    </div>
  );
}

function ScheduleResult({
  testId,
  jobs,
}: {
  testId?: string;
  jobs: Array<{ label: string; job: JobOutcome }>;
}) {
  return (
    <div className="mt-3 space-y-3">
      {testId ? <p className="font-mono text-xs text-slate-600">Test ID {testId}</p> : null}
      {jobs.map(({ label, job }) => {
        const tone = statusTone(job);
        const errors = Array.isArray(job.errors) ? job.errors : [];
        const warnings = Array.isArray(job.warnings) ? job.warnings : [];
        const ended = job.finished ? "Finished" : job.status === "not_found" ? "Not found" : "Still running";
        return (
          <section key={`${label}-${job.job_id ?? "none"}`} className="rounded-xl border border-white/80 bg-white p-3">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">{job.workspace || "Workspace"}</p>
                {job.job_id ? <p className="font-mono text-xs text-slate-500">Job {job.job_id}</p> : null}
                {job.source_name ? (
                  <p className="font-mono text-xs text-slate-500">Source {job.source_name}</p>
                ) : null}
              </div>
              <span
                className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                  tone === "good"
                    ? "bg-emerald-100 text-emerald-800"
                    : tone === "bad"
                      ? "bg-rose-100 text-rose-800"
                      : "bg-amber-100 text-amber-900"
                }`}
              >
                {ended}
                {job.status ? ` · ${job.status}` : ""}
              </span>
            </div>
            {job.time_finished || job.time_started ? (
              <p className="mt-2 text-xs text-slate-500">
                {job.time_started ? `Started ${job.time_started}` : ""}
                {job.time_started && job.time_finished ? " · " : ""}
                {job.time_finished ? `Ended ${job.time_finished}` : ""}
              </p>
            ) : null}
            {job.log_summary || job.status_message ? (
              <p className="mt-2 text-sm text-slate-700">{job.log_summary || job.status_message}</p>
            ) : null}
            {errors.length > 0 ? (
              <div className="mt-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-rose-700">Errors</p>
                <ul className="mt-1 max-h-40 space-y-1 overflow-auto font-mono text-[11px] leading-5 text-rose-900">
                  {errors.map((line, index) => (
                    <li key={`${index}-${line.slice(0, 24)}`}>{line}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            {warnings.length > 0 ? (
              <div className="mt-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-amber-800">Warnings</p>
                <ul className="mt-1 max-h-28 space-y-1 overflow-auto font-mono text-[11px] leading-5 text-amber-950">
                  {warnings.map((line, index) => (
                    <li key={`${index}-${line.slice(0, 24)}`}>{line}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </section>
        );
      })}
    </div>
  );
}

function formatCell(value: unknown): string {
  if (value == null) return "—";
  if (Array.isArray(value)) return value.join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}
