import type { ActionResult, Credentials } from "./types";

const FILE_FIELDS = new Set(["workspace", "main_workspace", "receiver_workspace", "excel"]);

export async function runAction(
  actionId: string,
  credentials: Credentials,
  params: Record<string, string | boolean | number>,
  files: Record<string, File>,
): Promise<ActionResult> {
  const payload = {
    credentials: {
      url: credentials.url,
      username: credentials.username,
      password: credentials.password,
      ca_bundle: credentials.caBundle || null,
      use_proxy: credentials.useProxy,
      http_proxy: credentials.httpProxy,
      https_proxy: credentials.httpsProxy,
      bypass_proxy: credentials.bypassProxy,
    },
    params,
  };

  const hasFiles = Object.values(files).some(Boolean);
  let response: Response;

  if (hasFiles) {
    const form = new FormData();
    form.append("payload", JSON.stringify(payload));
    for (const [key, file] of Object.entries(files)) {
      if (file) form.append(key, file);
    }
    response = await fetch(`/api/actions/${actionId}`, {
      method: "POST",
      body: form,
    });
  } else {
    response = await fetch(`/api/actions/${actionId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  const text = await response.text();
  let parsed: ActionResult | null = null;
  try {
    parsed = text ? (JSON.parse(text) as ActionResult) : null;
  } catch {
    parsed = null;
  }

  if (parsed && typeof parsed.summary === "string") {
    return parsed;
  }

  if (!response.ok) {
    if (response.status >= 500) {
      throw new Error(
        "The local API on port 8000 is not running or crashed. In a second terminal run: py -m uvicorn app:app --app-dir server --reload --port 8000",
      );
    }
    throw new Error(text || `Request failed (${response.status})`);
  }

  throw new Error("The API returned an empty response.");
}

export { FILE_FIELDS };
