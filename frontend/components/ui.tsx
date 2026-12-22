"use client";
import { useState } from "react";
import { usePoll } from "@/lib/usePoll";
import { API, Businesses, CLAUDE_CHAT, ContentItem, Point, Task, VIDEO_REQUEST, post } from "@/lib/api";
import { promptFor } from "@/lib/prompts";

/** Each business keeps its colour everywhere. */
export const COLORS: Record<string, string> = {
  "code-craft-space": "#257de0", "product-shelf": "#f47230", patchlet: "#00b894", "fun-factory": "#f2a600",
};
export function BizName({ id, businesses }: { id: string; businesses: Businesses | null }) {
  return <span className="biz"><i className="dot" style={{ background: COLORS[id] }} aria-hidden />{businesses?.[id]?.name ?? id}</span>;
}

/** Copies text, also in browsers that block the clipboard API. */
export async function copyText(text: string) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* try the older way */ }
  const box = document.createElement("textarea");
  box.value = text;
  box.style.cssText = "position:fixed;opacity:0";
  document.body.append(box);
  box.select();
  const ok = document.execCommand("copy");
  box.remove();
  return ok;
}

/** A ready-made request for Claude: copy it, or read it first. */
export function Prompt({ text, label = "Copy fix prompt", open }: { text: string; label?: string; open?: boolean }) {
  const [state, setState] = useState("");
  const copy = async () => {
    if (!(await copyText(text))) { setState("Couldn't copy. Open the prompt and copy it by hand."); return false; }
    setState("Copied ✓");
    setTimeout(() => setState(""), 2500);
    return true;
  };
  return (
    <div className="prompt">
      <div className="row">
        <button onClick={copy}>{label}</button>
        {open && CLAUDE_CHAT && <button onClick={async () => { if (await copy()) window.location.href = CLAUDE_CHAT; }}>Copy and open Claude</button>}
        <span className="muted" role="status">{state}</span>
      </div>
      <details><summary className="muted">Read the prompt</summary><pre>{text}</pre></details>
    </div>
  );
}

/** A small trend line. Needs at least two days of numbers. */
export function Spark({ points, label }: { points: Point[]; label: string }) {
  const [hover, setHover] = useState<number | null>(null);
  if (points.length < 2) return null;
  const W = 110, H = 40, vals = points.map((p) => p.value), min = Math.min(...vals), span = Math.max(...vals) - min || 1;
  const xy = vals.map((v, i) => [4 + (i * (W - 8)) / (vals.length - 1), H - 5 - ((v - min) / span) * (H - 10)]);
  const p = hover === null ? null : points[hover];
  return (
    <div className="spark">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={`${label}, ${points[0].date} to ${points[points.length - 1].date}`}
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const box = e.currentTarget.getBoundingClientRect();
          setHover(Math.max(0, Math.min(vals.length - 1, Math.round(((e.clientX - box.left) / box.width) * (vals.length - 1)))));
        }}>
        <polyline points={xy.map((c) => c.join(",")).join(" ")} fill="none" stroke="var(--spark)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {hover !== null && <circle cx={xy[hover][0]} cy={xy[hover][1]} r="4" fill="var(--accent)" stroke="var(--card)" strokeWidth="2" />}
      </svg>
      {p && <span className="tip">{p.date}: {p.value}</span>}
    </div>
  );
}

/** Claude makes the videos: this copies the request, then opens the chat to paste it in. */
export function VideoButton() {
  const [asked, setAsked] = useState<"" | "copied" | "not copied">("");
  if (!CLAUDE_CHAT) return null;
  const ask = async () => {
    setAsked((await copyText(VIDEO_REQUEST)) ? "copied" : "not copied");
    window.location.href = CLAUDE_CHAT;
  };
  return (
    <>
      <button className="primary wide" onClick={ask}>Create video</button>
      {asked
        ? <div className="ask" role="status"><b>{asked === "copied" ? "Request copied. Paste it in the Claude chat and press Enter." : "Copy this into the Claude chat and press Enter:"}</b><p>{VIDEO_REQUEST}</p><a href={CLAUDE_CHAT}>Open the chat again</a></div>
        : <p className="muted">Opens your Claude chat, on the computer with the Claude app</p>}
    </>
  );
}

export function TaskRow({ task, businesses, onChange, compact }: { task: Task; businesses: Businesses | null; onChange: () => void; compact?: boolean }) {
  const set = async (status: Task["status"]) => { await post(`/tasks/${task.id}/status`, { status }); onChange(); };
  return (
    <li className={`task ${task.status}`}>
      <input type="checkbox" checked={task.status === "done"} aria-label={`Mark done: ${task.finding}`} onChange={(e) => set(e.target.checked ? "done" : "open")} />
      <div className="task-body">
        <div className="task-title">{task.finding}</div>
        {!compact && task.suggestion && <div className="muted">{task.suggestion}</div>}
        {!compact && task.status === "open" && task.source === "video" && <div className="create"><VideoButton /></div>}
        {!compact && task.status === "open" && task.source !== "video" && businesses?.[task.business] && <Prompt text={promptFor(businesses[task.business], [task])} />}
        {compact && <div className="muted"><BizName id={task.business} businesses={businesses} /></div>}
      </div>
      {task.source === "by_hand" ? <span className="pill">check by hand</span> : <span className={`pill ${task.severity}`}>{task.severity}</span>}
      {!compact && task.status !== "done" && (
        <button className="link" onClick={() => set(task.status === "ignored" ? "open" : "ignored")}>{task.status === "ignored" ? "Restore" : "Ignore"}</button>
      )}
    </li>
  );
}

/** An image, or a video: a still in lists, playable when opened. */
export function Media({ path, alt = "", play = false }: { path: string; alt?: string; play?: boolean }) {
  const src = `${API}/media/${path}`;
  if (!path.endsWith(".mp4")) return <img src={src} alt={alt} />;
  return play ? <video src={`${src}#t=0.1`} controls playsInline preload="metadata" aria-label={alt} /> : <video src={`${src}#t=14.9`} muted playsInline preload="metadata" aria-hidden />;
}

export function captionOf(item: ContentItem) {
  const tags = (item.hashtags ?? []).map((t) => (t.startsWith("#") ? t : `#${t}`)).join(" ");
  return [item.caption, tags].filter(Boolean).join("\n\n");
}

/** One thing an agent made, with the buttons to use it. */
export function Output({ item, businesses, onChange }: { item: ContentItem; businesses: Businesses | null; onChange: () => unknown }) {
  const [copied, setCopied] = useState(false);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [step, setStep] = useState<"" | "confirm" | "publishing">("");
  const [message, setMessage] = useState("");
  const [drawing, setDrawing] = useState("");
  const { data: styles } = usePoll<Record<string, string>>("/styles", 600000);
  const blog = item.kind === "blog_post";
  const copy = async () => {
    await navigator.clipboard.writeText(blog ? `# ${item.title}\n\n${item.caption}` : captionOf(item));
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  const open = () => { setTitle(item.title ?? ""); setText(item.caption ?? ""); setEditing(true); };
  const save = async () => {
    try { await post(`/content/${item.id}/edit`, { title, caption: text }); setEditing(false); setMessage(""); onChange(); }
    catch (e) { setMessage((e as Error).message); }
  };
  const restyle = async (style: string) => {
    setDrawing(style);
    setMessage("");
    try { await post(`/content/${item.id}/style`, { style }); await onChange(); }
    catch (e) { setMessage((e as Error).message); }
    setDrawing("");
  };
  const inDatabase = businesses?.[item.business]?.blog?.store === "database";
  const unpublish = async () => {
    try { await post(`/content/${item.id}/unpublish`, {}); setMessage(""); onChange(); }
    catch (e) { setMessage((e as Error).message); }
  };
  const publish = async () => {
    setStep("publishing");
    try { await post(`/content/${item.id}/publish`, {}); setMessage(inDatabase ? "Saved in your blog database. The website shows it once it reads its posts from there." : "Committed to GitHub. The post is live in a few minutes."); onChange(); }
    catch (e) { setMessage((e as Error).message); }
    setStep("");
  };
  const biz = businesses?.[item.business];
  const draft = item.status === "pending";
  const mark = async (status: string) => { await post(`/content/${item.id}/status`, { status }); onChange(); };
  return (
    <article className="output">
      <div className="row between"><h3>{item.title}</h3><span className={`pill ${item.status}`}>{item.status === "pending" ? "draft" : item.status}</span></div>
      {item.media_path && <Media path={item.media_path} alt={item.alt_text ?? ""} play />}
      {draft && styles && item.extra?.words && (
        <div className="row designs" role="group" aria-label="Design">
          <span className="muted">Design</span>
          {Object.entries(styles).map(([id, name]) => (
            <button key={id} aria-pressed={item.extra?.style === id} disabled={drawing !== "" || item.extra?.style === id} onClick={() => restyle(id)}>{drawing === id ? "Drawing…" : name}</button>
          ))}
        </div>
      )}
      {blog && item.caption && (
        <dl className="seo">
          <dt>Slug</dt><dd>{item.extra?.slug}</dd>
          <dt>Description</dt><dd>{item.extra?.meta_description}</dd>
          <dt>Keyword</dt><dd>{item.extra?.primary_keyword}</dd>
        </dl>
      )}
      <div className="row">
        {item.url && <a className="btn" href={item.url} target="_blank" rel="noreferrer">Open live post</a>}
        {item.media_path && <a className="btn" href={`${API}/media/${item.media_path}`} target="_blank" rel="noreferrer">{item.kind === "video" ? "Open video" : "Open image"}</a>}
        {item.caption && <button onClick={copy}>{copied ? "Copied ✓" : blog ? "Copy post" : "Copy caption"}</button>}
        {draft && !editing && item.caption && <button onClick={open}>Edit</button>}
        {blog && draft && biz?.blog && !editing && <button className="primary" disabled={step !== ""} onClick={() => setStep("confirm")}>{step === "publishing" ? "Publishing…" : inDatabase ? "Accept and publish" : "Publish to site"}</button>}
        {item.status !== "posted" && !(blog && biz?.blog) && <button className={blog ? "" : "primary"} onClick={() => mark("posted")}>{blog ? "Mark published" : "Mark posted"}</button>}
        {item.status === "posted" && item.external_id?.startsWith("db:") && <button onClick={unpublish}>Unpublish</button>}
        {item.status === "pending" && <button onClick={() => mark("rejected")}>Reject</button>}
      </div>
      {step === "confirm" && (
        <div className="notice"><p><b>Publish this post on {biz?.name}?</b> {inDatabase ? "It is saved in your blog database, which your website reads its posts from. You can unpublish it later." : "It is committed to GitHub and goes live on your website."}</p>
          <div className="row"><button className="primary" onClick={publish}>Yes, publish</button><button onClick={() => setStep("")}>Cancel</button></div></div>
      )}
      {blog && draft && biz && !biz.blog && <p className="notice">{biz.name} has no blog section on its website yet, so this can&apos;t be published from here. You can copy it.</p>}
      {message && <p className={`notice ${item.status === "posted" ? "" : "bad"}`} role="status">{message}</p>}
      {editing ? (
        <div className="editor">
          <label>Title<input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label>{blog ? "Post (Markdown)" : "Caption"}<textarea value={text} rows={blog ? 24 : 10} onChange={(e) => setText(e.target.value)} /></label>
          <div className="row"><button className="primary" disabled={!title.trim() || !text.trim()} onClick={save}>Save</button><button onClick={() => setEditing(false)}>Cancel</button></div>
        </div>
      ) : item.caption && <div className={blog ? "text long" : "text"}>{captionOf(item)}</div>}
      {item.alt_text && <p className="muted">Alt text: {item.alt_text}</p>}
    </article>
  );
}
