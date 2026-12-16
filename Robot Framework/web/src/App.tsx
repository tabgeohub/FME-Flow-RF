import {
  Bell,
  Boxes,
  CalendarClock,
  FolderGit2,
  KeyRound,
  Link2,
  Loader2,
  PlugZap,
  Search,
  ShieldCheck,
  Workflow,
} from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { runAction } from "./api";
import { ACTIONS, CATEGORIES, WORKFLOW, getAction } from "./catalog";
import ActionDrawer from "./components/ActionDrawer";
import type { ActionDef, CategoryId, ConnectionState, Credentials } from "./types";

const ICONS: Record<CategoryId, typeof PlugZap> = {
  connection: PlugZap,
  repositories: FolderGit2,
  workspaces: Boxes,
  connections: Link2,
  tokens: KeyRound,
  notifications: Bell,
  schedules: CalendarClock,
};

const STORAGE_KEY = "fme-console-settings";

function loadSettings(): Credentials {
  const fallback: Credentials = {
    url: "https://tst-fmeflow.intranet.rijkswaterstaat.nl",
    username: "",
    password: "",
    caBundle: "",
  };
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<Credentials>;
    return {
      ...fallback,
      url: parsed.url || fallback.url,
      username: parsed.username || "",
      caBundle: parsed.caBundle || "",
    };
  } catch {
    return fallback;
  }
}

function saveSettings(credentials: Credentials) {
  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      url: credentials.url,
      username: credentials.username,
      caBundle: credentials.caBundle,
    }),
  );
}

export default function App() {
  const [credentials, setCredentials] = useState<Credentials>(loadSettings);
  const [connection, setConnection] = useState<ConnectionState>("idle");
  const [connectionNote, setConnectionNote] = useState("");
  const [category, setCategory] = useState<CategoryId | "all">("all");
  const [query, setQuery] = useState("");
  const [active, setActive] = useState<ActionDef | null>(null);
  const [checking, setChecking] = useState(false);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return ACTIONS.filter((action) => {
      const matchesCategory = category === "all" || action.category === category;
      const haystack = `${action.title} ${action.description} ${action.file}`.toLowerCase();
      return matchesCategory && (!needle || haystack.includes(needle));
    });
  }, [category, query]);

  function updateCredentials(patch: Partial<Credentials>) {
    setCredentials((current) => {
      const next = { ...current, ...patch };
      saveSettings(next);
      return next;
    });
    if (connection === "connected") setConnection("idle");
  }

  async function testConnection() {
    setChecking(true);
    setConnection("checking");
    try {
      const result = await runAction("01_connection", credentials, {}, {});
      if (result.ok) {
        setConnection("connected");
        setConnectionNote(result.summary);
      } else {
        setConnection("failed");
        setConnectionNote(result.hint ? `${result.summary} ${result.hint}` : result.summary);
      }
    } catch (err) {
      setConnection("failed");
      setConnectionNote(err instanceof Error ? err.message : "Could not reach the local API.");
    } finally {
      setChecking(false);
    }
  }

  const ready = Boolean(credentials.username && credentials.password);

  return (
    <div className="min-h-screen bg-[radial-gradient(1200px_600px_at_0%_-10%,#d9efff_0%,transparent_55%),linear-gradient(180deg,#f5f8fc_0%,#eef3f8_100%)]">
      <div className="mx-auto flex min-h-screen max-w-[1440px]">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-slate-200/80 bg-ink-950 px-4 py-6 text-slate-200 lg:flex">
          <div className="px-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-river-600 text-white">
              <Workflow className="h-5 w-5" />
            </div>
            <h1 className="mt-4 text-lg font-semibold text-white">FME Flow Console</h1>
            <p className="mt-1 text-xs leading-5 text-slate-400">
              Each Robot test is an action you can fill in and run.
            </p>
          </div>

          <nav className="mt-8 space-y-1">
            <NavButton active={category === "all"} onClick={() => setCategory("all")} label="All actions" />
            {CATEGORIES.map((item) => {
              const Icon = ICONS[item.id];
              return (
                <NavButton
                  key={item.id}
                  active={category === item.id}
                  onClick={() => setCategory(item.id)}
                  label={item.label}
                  icon={<Icon className="h-4 w-4" />}
                />
              );
            })}
          </nav>

          <div className="mt-auto rounded-2xl bg-white/5 p-3 text-xs leading-5 text-slate-400">
            <p className="font-medium text-slate-200">Recommended path</p>
            <p className="mt-1">Connect → repository → workspaces → connection → topic → notify → schedule.</p>
          </div>
        </aside>

        <main className="min-w-0 flex-1 px-4 py-6 sm:px-8">
          <div className="mb-4 flex gap-2 overflow-x-auto pb-1 lg:hidden">
            <Chip active={category === "all"} onClick={() => setCategory("all")} label="All" />
            {CATEGORIES.map((item) => (
              <Chip
                key={item.id}
                active={category === item.id}
                onClick={() => setCategory(item.id)}
                label={item.label}
              />
            ))}
          </div>
          <header className="rounded-3xl border border-white/80 bg-white/80 p-5 shadow-card backdrop-blur">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-river-600">
                  Internal FME Flow
                </p>
                <h2 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950">
                  Run FME actions without Robot files
                </h2>
                <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-600">
                  Fill in names, descriptions, and documents, then run the same steps as the test suite.
                  Passwords stay in this browser session and are not written to disk.
                </p>
              </div>
              <StatusChip state={connection} note={connectionNote} />
            </div>

            <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              <Field
                label="FME URL"
                value={credentials.url}
                onChange={(value) => updateCredentials({ url: value })}
                placeholder="https://host"
              />
              <Field
                label="Username"
                value={credentials.username}
                onChange={(value) => updateCredentials({ username: value })}
                placeholder="FME account"
              />
              <Field
                label="Password"
                type="password"
                value={credentials.password}
                onChange={(value) => updateCredentials({ password: value })}
                placeholder="Not stored"
              />
              <Field
                label="CA bundle path (optional)"
                value={credentials.caBundle}
                onChange={(value) => updateCredentials({ caBundle: value })}
                placeholder="C:\certificates\rws-ca-bundle.pem"
              />
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => void testConnection()}
                disabled={!ready || checking}
                className="inline-flex items-center gap-2 rounded-xl bg-river-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-river-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {checking ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
                Test connection
              </button>
              <p className="text-xs text-slate-500">
                Uses Basic Auth against <span className="font-mono">/fmeapiv4</span>, skipping inherited proxies.
              </p>
            </div>
          </header>

          <section className="mt-6">
            <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
              <Workflow className="h-4 w-4 text-river-600" />
              Suggested workflow
            </div>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-7">
              {WORKFLOW.map((item) => {
                const action = getAction(item.actionId);
                return (
                  <button
                    key={item.actionId}
                    type="button"
                    onClick={() => action && setActive(action)}
                    className="rounded-2xl border border-slate-200 bg-white px-3 py-3 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-river-500 hover:shadow-card"
                  >
                    <span className="text-[11px] font-semibold text-river-600">Step {item.step}</span>
                    <span className="mt-1 block text-sm font-semibold text-slate-900">{item.title}</span>
                    <span className="mt-1 block truncate text-xs text-slate-500">{action?.title}</span>
                  </button>
                );
              })}
            </div>
          </section>

          <section className="mt-8">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold text-slate-950">
                  {category === "all" ? "All actions" : CATEGORIES.find((item) => item.id === category)?.label}
                </h3>
                <p className="text-sm text-slate-500">{filtered.length} action{filtered.length === 1 ? "" : "s"}</p>
              </div>
              <label className="relative w-full max-w-sm">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search actions, files, or keywords"
                  className="field-input pl-9"
                />
              </label>
            </div>

            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {filtered.map((action) => {
                const Icon = ICONS[action.category];
                return (
                  <button
                    key={action.id}
                    type="button"
                    onClick={() => setActive(action)}
                    className="group rounded-3xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-river-500 hover:shadow-card"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-river-50 text-river-700">
                        <Icon className="h-5 w-5" />
                      </span>
                      <span className="rounded-full bg-slate-100 px-2 py-1 font-mono text-[10px] text-slate-500">
                        {action.file.replace("tests/", "")}
                      </span>
                    </div>
                    <h4 className="mt-4 text-base font-semibold text-slate-950 group-hover:text-river-700">
                      {action.title}
                    </h4>
                    <p className="mt-1 text-sm leading-6 text-slate-600">{action.description}</p>
                    <p className="mt-4 text-xs font-medium text-river-600">Open and fill in →</p>
                  </button>
                );
              })}
            </div>
          </section>
        </main>
      </div>

      {active ? (
        <ActionDrawer action={active} credentials={credentials} onClose={() => setActive(null)} />
      ) : null}
    </div>
  );
}

function NavButton({
  active,
  onClick,
  label,
  icon,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
  icon?: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-sm transition ${
        active ? "bg-white/10 text-white" : "text-slate-400 hover:bg-white/5 hover:text-white"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}

function Chip({
  active,
  onClick,
  label,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`shrink-0 rounded-full px-3 py-1.5 text-sm font-medium ${
        active ? "bg-river-600 text-white" : "bg-white text-slate-700 shadow-sm"
      }`}
    >
      {label}
    </button>
  );
}

function Field({
  label,
  value,
  onChange,
  type = "text",
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
}) {
  return (
    <label className="block">
      <span className="field-label">{label}</span>
      <input
        type={type}
        className="field-input"
        value={value}
        placeholder={placeholder}
        autoComplete={type === "password" ? "off" : "on"}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

function StatusChip({ state, note }: { state: ConnectionState; note: string }) {
  const styles: Record<ConnectionState, string> = {
    idle: "bg-slate-100 text-slate-600",
    checking: "bg-amber-50 text-amber-800",
    connected: "bg-emerald-50 text-emerald-700",
    failed: "bg-rose-50 text-rose-700",
  };
  const labels: Record<ConnectionState, string> = {
    idle: "Not tested",
    checking: "Checking…",
    connected: "Connected",
    failed: "Failed",
  };
  return (
    <div className="max-w-sm text-right">
      <span className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${styles[state]}`}>
        {labels[state]}
      </span>
      {note ? <p className="mt-2 text-xs leading-5 text-slate-500">{note}</p> : null}
    </div>
  );
}
