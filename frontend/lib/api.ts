/** True in the version on the web host, which has a login. */
export const ONLINE = process.env.NEXT_PUBLIC_ONLINE === "1";
export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Business = { name: string; site: string | null; repo?: string | null; folder?: string; app_folder?: string; instagram: string | null; play_package?: string; agents: string[]; blog?: { store?: string }; contact?: boolean; api_key?: string; shop?: boolean; journal?: boolean; sellers?: boolean };
export type Businesses = Record<string, Business>;

export type Run = {
  id: number; business: string; agent: string; status: "running" | "succeeded" | "failed";
  summary: string | null; error: string | null; model: string | null; cost_usd: number; input_tokens: number; output_tokens: number; started_at: string; finished_at: string | null;
};

export type ContentItem = {
  id: number; run_id: number | null; business: string; kind: "instagram_post" | "blog_post" | "video"; title: string | null;
  caption: string | null; alt_text: string | null; hashtags: string[] | null; media_path: string | null; url: string | null; external_id: string | null;
  status: "pending" | "approved" | "posted" | "rejected"; extra: (Record<string, string> & { words?: object }) | null; created_at: string;
};

export type Task = {
  id: number; business: string; week: string; severity: "high" | "medium" | "low"; finding: string;
  suggestion: string | null; status: "open" | "done" | "ignored"; source: string; created_at: string;
  events: { action: "found" | "fixed" | "reopened" | "ignored"; by: "you" | "check"; at: string }[];
};

export type ContactMessage = {
  id: number; business: string; name: string; email: string; phone: string; company: string; package: string; timeline: string;
  message: string; status: "new" | "read"; created_at: string;
  kind?: "question" | "problem" | "idea" | null; source?: "website" | "app" | null; app_version?: string | null; device?: string | null; uid?: string | null;
};

export type PatchletOverview = {
  people: number; new_this_week: number; active_today: number; pages: number; downloads: number;
  days: { day: string; pages: number; downloads: number; active: number }[];
};
export type PatchletPerson = { uid: string; name: string; email: string; joined: string; last_seen: string; pages: number; downloads: number; current: number; longest: number };
export type PatchletPersonDetail = {
  uid: string; name: string; email: string; joined: string; last_seen: string; current_streak: number; longest_streak: number; total_days: number;
  nickname: string | null; nickname_blocked: boolean; on_leaderboard: boolean; messages: number; days: { day: string; pages: number; downloads: Record<string, number> }[];
};

export type ShelfSellers = {
  sellers: number; new_this_week: number; with_products: number; products: number; max_products: number; found: number;
  people: { id: string; email: string; joined: string; name: string | null; slug: string | null; template: string | null; changed: string | null; products: number }[];
  requests: { id: string; email: string; shop_name: string; shop_slug: string; wanted: string; note: string; created_at: string }[];
};

export type Product = { id: number; name: string; total_cost: number; quantity: number; sale_price: number; sold: number; earned: number };
export type Sale = { id: number; product_id: number | null; quantity: number; amount: number; date: string; note: string };
export type ShopData = { products: Product[]; sales: Sale[] };

export type Point = { date: string; value: number };
export type Connection = { platform: string; label: string; status: "connected" | "setup" | "error"; detail: string };
export type Breakdown = { label: string; value: number; before: number };
export type Analytics = Record<string, { metrics: Record<string, Point[]>; breakdowns: Record<string, Breakdown[]>; connections: Connection[]; last_update: string | null; last_weekly_check: string | null }>;
export type Costs = { month_total_usd: number; all_total_usd: number; provider: string; model: string; models_used: { model: string; runs: number }[]; budget_usd: number; month_tokens: number; all_tokens: number; breakdown: { business: string; tokens: number }[] };

async function read<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, { cache: "no-store", ...init });
  if (res.status === 401) window.location.href = "/login"; // signed out, or the login ran out
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : `${path}: ${res.status}`);
  }
  return res.json();
}

export function get<T>(path: string) {
  return read<T>(path);
}

export function post<T>(path: string, body: unknown) {
  return read<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

export function remove<T>(path: string) {
  return read<T>(path, { method: "DELETE" });
}

/** What each create button makes. Agents that aren't built yet have ready: false. */
/** Videos are made by Claude itself, so their button opens the Claude chat set in frontend/.env.local. */
export const CLAUDE_CHAT = process.env.NEXT_PUBLIC_CLAUDE_CHAT ?? "";
export const VIDEO_REQUEST =
  "Make another Fun Factory video with the animate skill. Don't ask questions: choose a new theme that we haven't used, then add it to the online dashboard as a draft with a caption and hashtags (python -m app.website add-video, in D:\\Business AI AGENT\\backend).";

export const CREATE: Record<string, { label: string; ready: boolean }> = {
  blog: { label: "Create blog post", ready: true },
  instagram: { label: "Create Instagram post", ready: !ONLINE },
  video: { label: "Create video", ready: !!CLAUDE_CHAT },
};

export const AGENT_LABEL: Record<string, string> = {
  blog: "Blog post", instagram: "Instagram post", video: "Video", analytics: "Daily analytics", weekly_check: "Weekly check",
};

/** "nvidia/nemotron-3.5-super-vl:free" -> "Nemotron 3.5 Super VL (free)" */
export function modelName(id: string): string {
  const [name, tag] = id.split("/").pop()!.split(":");
  const words = name.split("-").map((w) => (w.length <= 3 && !/^(pro|max)$/.test(w) ? w.toUpperCase() : w[0].toUpperCase() + w.slice(1)));
  return words.join(" ") + (tag === "free" ? " (free)" : "");
}
/** Small amounts keep their cents of a cent, so a cost never looks like zero when it isn't. */
export const usd = (v: number) => `$${v.toFixed(v > 0 && v < 0.01 ? 4 : 2)}`;

/** The API stores UTC without a time zone. */
export const asDate = (utc: string) => new Date(utc.endsWith("Z") ? utc : utc + "Z");

export function ago(utc: string | null): string {
  if (!utc) return "never";
  const min = Math.round((Date.now() - asDate(utc).getTime()) / 60000);
  if (min < 1) return "just now";
  if (min < 60) return `${min} min ago`;
  if (min < 48 * 60) return `${Math.round(min / 60)} h ago`;
  return `${Math.round(min / 1440)} days ago`;
}
