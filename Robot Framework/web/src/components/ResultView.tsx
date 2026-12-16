import { CheckCircle2, Copy, TriangleAlert } from "lucide-react";
import { useState } from "react";
import type { ActionResult } from "../types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asRows(data: unknown): Array<Record<string, unknown>> | null {
  if (!isRecord(data)) return null;
  for (const key of ["connections", "paths", "parameters"]) {
    const value = data[key];
    if (Array.isArray(value) && value.every(isRecord)) return value;
  }
  return null;
}

export default function ResultView({ result }: { result: ActionResult }) {
  const [copied, setCopied] = useState(false);
  const rows = asRows(result.data);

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

      {result.data != null ? (
        <pre className="mt-3 max-h-72 overflow-auto rounded-xl bg-slate-900 p-3 font-mono text-[11px] leading-5 text-slate-100">
          {JSON.stringify(result.data, null, 2)}
        </pre>
      ) : null}
    </div>
  );
}

function formatCell(value: unknown): string {
  if (value == null) return "—";
  if (Array.isArray(value)) return value.join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}
