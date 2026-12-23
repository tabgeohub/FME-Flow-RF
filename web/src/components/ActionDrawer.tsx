import { Clock3, FileCode2, Loader2, Play, X } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { FILE_FIELDS, runAction } from "../api";
import type { ActionDef, ActionResult, Credentials, FieldDef } from "../types";
import ExcelCopyPanel from "./ExcelCopyPanel";
import ResultView from "./ResultView";

type Props = {
  action: ActionDef;
  credentials: Credentials;
  onClose: () => void;
};

type FormValue = string | boolean | number | File | undefined;

export default function ActionDrawer({ action, credentials, onClose }: Props) {
  const initial = useMemo(() => buildInitial(action.fields), [action]);
  const [values, setValues] = useState<Record<string, FormValue>>(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [excelFile, setExcelFile] = useState("");
  const [excelRefresh, setExcelRefresh] = useState(0);
  const excelAction = action.id === "nma_upload_excel";

  useEffect(() => {
    setValues(buildInitial(action.fields));
    setResult(null);
    setError("");
    setExcelFile("");
    setExcelRefresh((current) => current + 1);
  }, [action]);

  function setValue(name: string, value: FormValue) {
    setValues((current) => ({ ...current, [name]: value }));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const params: Record<string, string | boolean | number> = {};
      const files: Record<string, File> = {};
      for (const field of action.fields) {
        const value = values[field.name];
        if (FILE_FIELDS.has(field.name)) {
          if (value instanceof File) files[field.name] = value;
          continue;
        }
        if (field.type === "checkbox") {
          params[field.name] = Boolean(value);
        } else if (value !== undefined && value !== "") {
          params[field.name] = value as string | number;
        }
      }
      const missing = action.fields.filter((field) => {
        if (!field.required) return false;
        const value = values[field.name];
        if (field.type === "checkbox") return value !== true;
        if (field.type === "file") return !(value instanceof File);
        return value === undefined || value === "";
      });
      if (missing.length) {
        throw new Error(`Fill in: ${missing.map((field) => field.label).join(", ")}`);
      }
      if (excelAction) {
        if (!excelFile) throw new Error("Choose one Excel file from the list.");
        params.file = excelFile;
      }
      const next = await runAction(action.id, credentials, params, files);
      if (excelAction && next.ok) setExcelRefresh((current) => current + 1);
      setResult(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The action failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <button
        type="button"
        className="absolute inset-0 bg-slate-900/30 backdrop-blur-[2px]"
        aria-label="Close action"
        onClick={onClose}
      />
      <aside className="relative z-10 flex h-full w-full max-w-xl flex-col bg-white shadow-drawer">
        <header className="flex items-start justify-between gap-4 border-b border-slate-100 px-6 py-5">
          <div>
            <p className="mb-1 inline-flex items-center gap-1.5 font-mono text-[11px] text-slate-500">
              <FileCode2 className="h-3.5 w-3.5" />
              {action.file}
            </p>
            <h2 className="text-xl font-semibold tracking-tight text-slate-950">{action.title}</h2>
            <p className="mt-1 text-sm leading-6 text-slate-600">{action.description}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full p-2 text-slate-500 hover:bg-slate-100"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        <form onSubmit={(event) => void onSubmit(event)} className="flex min-h-0 flex-1 flex-col">
          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
            <p className="rounded-2xl bg-slate-50 px-4 py-3 text-sm leading-6 text-slate-600">
              {action.details}
            </p>
            {action.duration === "long" ? (
              <p className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
                <Clock3 className="h-4 w-4" />
                This can take several minutes while FME jobs finish.
              </p>
            ) : null}

            {action.fields.length === 0 ? (
              <p className="text-sm text-slate-500">
                This action uses the connection settings at the top of the page. No extra fields are needed.
              </p>
            ) : (
              action.fields.map((field) => (
                <FieldControl
                  key={field.name}
                  field={field}
                  value={values[field.name]}
                  onChange={(value) => setValue(field.name, value)}
                />
              ))
            )}

            {excelAction ? (
              <ExcelCopyPanel
                credentials={credentials}
                resource={String(values.resource ?? "SAPNMA_xlsDir")}
                folder={String(values.path ?? "")}
                selected={excelFile}
                onSelect={setExcelFile}
                refreshKey={excelRefresh}
                onRefresh={() => setExcelRefresh((current) => current + 1)}
              />
            ) : null}

            {error ? (
              <p className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                {error}
              </p>
            ) : null}
            {result ? <ResultView result={result} /> : null}
          </div>

          <footer className="border-t border-slate-100 px-6 py-4">
            {!credentials.username || !credentials.password ? (
              <p className="mb-3 text-sm text-amber-800">
                Enter username and password in the connection bar first.
              </p>
            ) : null}
            <button
              type="submit"
              disabled={busy || !credentials.username || !credentials.password}
              className={`inline-flex w-full items-center justify-center gap-2 rounded-2xl px-4 py-3 text-sm font-semibold text-white shadow-sm transition active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60 ${
                action.fields.some((field) => field.danger)
                  ? "bg-rose-600 hover:bg-rose-700"
                  : "bg-river-600 hover:bg-river-700"
              }`}
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              {busy ? "Running…" : excelAction ? "Copy selected Excel" : "Run action"}
            </button>
          </footer>
        </form>
      </aside>
    </div>
  );
}

function buildInitial(fields: FieldDef[]): Record<string, FormValue> {
  const values: Record<string, FormValue> = {};
  for (const field of fields) {
    if (field.type === "checkbox") values[field.name] = Boolean(field.defaultValue);
    else if (field.type === "file") values[field.name] = undefined;
    else values[field.name] = field.defaultValue ?? "";
  }
  return values;
}

function FieldControl({
  field,
  value,
  onChange,
}: {
  field: FieldDef;
  value: FormValue;
  onChange: (value: FormValue) => void;
}) {
  if (field.type === "checkbox") {
    return (
      <label className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3">
        <input
          type="checkbox"
          checked={value === true}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-1 h-4 w-4 rounded border-slate-300 text-river-600"
        />
        <span>
          <span className={`block text-sm font-medium ${field.danger ? "text-rose-700" : "text-slate-800"}`}>
            {field.label}
          </span>
          {field.help ? <span className="mt-1 block text-xs text-slate-500">{field.help}</span> : null}
        </span>
      </label>
    );
  }

  return (
    <label className="block">
      <span className="field-label">
        {field.label}
        {field.required ? <span className="ml-1 text-rose-500">*</span> : null}
      </span>
      {field.type === "textarea" ? (
        <textarea
          className="field-input min-h-[88px]"
          value={String(value ?? "")}
          placeholder={field.placeholder}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : field.type === "select" ? (
        <select
          className="field-input"
          value={String(value ?? "")}
          onChange={(event) => onChange(event.target.value)}
        >
          {(field.options ?? []).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      ) : field.type === "file" ? (
        <input
          type="file"
          accept={field.accept}
          className="field-input file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-sm file:font-medium"
          onChange={(event) => onChange(event.target.files?.[0])}
        />
      ) : (
        <input
          type={field.type}
          className="field-input"
          value={String(value ?? "")}
          placeholder={field.placeholder}
          onChange={(event) =>
            onChange(field.type === "number" ? Number(event.target.value) : event.target.value)
          }
        />
      )}
      {field.help ? <span className="mt-1.5 block text-xs leading-5 text-slate-500">{field.help}</span> : null}
    </label>
  );
}
