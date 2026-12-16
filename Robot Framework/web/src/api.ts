import type { ActionResult, Credentials } from "./types";

const FILE_FIELDS = new Set(["workspace", "main_workspace", "receiver_workspace"]);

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

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed (${response.status})`);
  }

  return (await response.json()) as ActionResult;
}

export { FILE_FIELDS };
