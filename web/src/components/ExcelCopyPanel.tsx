import { FileSpreadsheet, Loader2, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { runAction } from "../api";
import type { ActionResult, Credentials } from "../types";

type ExcelFile = {
  name: string;
  path: string;
  size: string | number;
  modified: string;
};

type Props = {
  credentials: Credentials;
  resource: string;
  folder: string;
  selected: string;
  onSelect: (path: string) => void;
  refreshKey: number;
  onRefresh: () => void;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readFiles(result: ActionResult): ExcelFile[] {
  if (!isRecord(result.data) || !Array.isArray(result.data.files)) return [];
  return result.data.files.flatMap((item) => {
    if (!isRecord(item) || typeof item.name !== "string") return [];
    return [
      {
        name: item.name,
        path: typeof item.path === "string" && item.path ? item.path : item.name,
        size: typeof item.size === "number" || typeof item.size === "string" ? item.size : "",
        modified: typeof item.modified === "string" ? item.modified : "",
      },
    ];
  });
}

function formatSize(value: string | number): string {
  const size = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(size) || size < 0) return "";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export function copyExcelName(filename: string): string {
  const dot = filename.lastIndexOf(".");
  if (dot <= 0) return `${filename}_copy`;
  return `${filename.slice(0, dot)}_copy${filename.slice(dot)}`;
}

export default function ExcelCopyPanel({
  credentials,
  resource,
  folder,
  selected,
  onSelect,
  refreshKey,
  onRefresh,
}: Props) {
  const [files, setFiles] = useState<ExcelFile[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      if (!credentials.username || !credentials.password) {
        setFiles([]);
        setError("");
        setNote("Enter username and password in the connection bar first.");
        return;
      }
      setLoading(true);
      setError("");
      setNote("");
      try {
        const result = await runAction(
          "nma_list_excel",
          credentials,
          { resource, path: folder },
          {},
        );
        if (cancelled) return;
        const next = readFiles(result);
        setFiles(next);
        if (!result.ok && next.length === 0) {
          setError(result.hint ? `${result.summary} ${result.hint}` : result.summary);
        } else {
          setNote(result.summary);
        }
        if (selected && !next.some((file) => file.path === selected || file.name === selected)) {
          onSelect("");
        }
      } catch (err) {
        if (!cancelled) {
          setFiles([]);
          setError(err instanceof Error ? err.message : "Could not list the Excel files.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [credentials, resource, folder, refreshKey]);

  const chosen = files.find((file) => file.path === selected || file.name === selected);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-slate-800">Excel files in {resource || "SAPNMA_xlsDir"}</p>
          <p className="text-xs text-slate-500">{folder ? `Folder ${folder}` : "Resource root"}</p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {loading ? (
        <p className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin" />
          Reading Excel files from FME Flow…
        </p>
      ) : null}

      {error ? (
        <p className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>
      ) : null}

      {!loading && !error && files.length === 0 ? (
        <p className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
          {note || "No Excel files are listed in this path."}
        </p>
      ) : null}

      {files.length > 0 ? (
        <div className="overflow-hidden rounded-2xl border border-slate-200">
          <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto">
            {files.map((file) => {
              const active = selected === file.path || selected === file.name;
              return (
                <li key={file.path}>
                  <label
                    className={`flex cursor-pointer items-start gap-3 px-4 py-3 ${
                      active ? "bg-river-50" : "bg-white hover:bg-slate-50"
                    }`}
                  >
                    <input
                      type="radio"
                      name="nma-excel-file"
                      className="mt-1 h-4 w-4 border-slate-300 text-river-600"
                      checked={active}
                      onChange={() => onSelect(file.path)}
                    />
                    <FileSpreadsheet className="mt-0.5 h-4 w-4 shrink-0 text-river-700" />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium text-slate-900">{file.name}</span>
                      <span className="mt-0.5 block text-xs text-slate-500">
                        {[formatSize(file.size), file.modified].filter(Boolean).join(" · ") || file.path}
                      </span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {chosen ? (
        <p className="rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-700">
          Copy name: <span className="font-medium">{copyExcelName(chosen.name)}</span>
        </p>
      ) : (
        <p className="text-sm text-slate-500">Choose one Excel file. The copy stays in this same path.</p>
      )}
    </div>
  );
}
