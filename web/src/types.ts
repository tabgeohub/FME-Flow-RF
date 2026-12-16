export type FieldType =
  | "text"
  | "password"
  | "textarea"
  | "number"
  | "file"
  | "checkbox"
  | "select";

export type FieldDef = {
  name: string;
  label: string;
  type: FieldType;
  required?: boolean;
  placeholder?: string;
  help?: string;
  defaultValue?: string | number | boolean;
  accept?: string;
  options?: { value: string; label: string }[];
  danger?: boolean;
};

export type CategoryId =
  | "connection"
  | "repositories"
  | "workspaces"
  | "connections"
  | "tokens"
  | "notifications"
  | "schedules"
  | "resources"
  | "automations";

export type ActionKind = "add" | "verify" | "update" | "delete";

export type ActionDef = {
  id: string;
  file: string;
  title: string;
  description: string;
  details: string;
  category: CategoryId;
  kind: ActionKind;
  duration?: "quick" | "medium" | "long";
  fields: FieldDef[];
};

export type Credentials = {
  url: string;
  username: string;
  password: string;
  caBundle: string;
  useProxy: boolean;
  httpProxy: string;
  httpsProxy: string;
  bypassProxy: boolean;
};

export type ActionResult = {
  ok: boolean;
  action_id: string;
  summary: string;
  hint?: string;
  http_status?: number | null;
  data?: unknown;
};

export type ConnectionState = "idle" | "checking" | "connected" | "failed";
