"use client";
import { useState } from "react";
import { Business, ContactMessage, ago, post, remove } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";
import PersonDrawer from "@/components/patchlet/PersonDrawer";

const KINDS = [["", "All kinds"], ["question", "Questions"], ["problem", "Problems"], ["idea", "Ideas"]];
const SOURCES = [["", "Website and app"], ["website", "Website"], ["app", "App"]];
const STEP = 100;

/** What people sent through the website's contact form. */
export default function Messages({ id, business }: { id: string; business: Business }) {
  const [kind, setKind] = useState("");
  const [source, setSource] = useState("");
  const [limit, setLimit] = useState(STEP);
  const [person, setPerson] = useState<string | null>(null);
  const query = new URLSearchParams({ business: id, limit: String(limit), ...(kind && { kind }), ...(source && { source }) });
  const { data, reload, failed } = usePoll<{ ready: boolean; messages: ContactMessage[]; total?: number; unread?: number }>(`/messages?${query}`, 15000);
  const [asking, setAsking] = useState<number | null>(null);
  const [error, setError] = useState("");
  const act = async (work: Promise<unknown>) => {
    try { await work; setError(""); setAsking(null); reload(); } catch { setError("That didn't work. Is the backend running?"); }
  };
  const fresh = data?.unread ?? data?.messages.filter((m) => m.status === "new").length ?? 0; // an older online version sends no unread
  return (
    <>
      <div className="section-head"><h2>Messages</h2><small>{fresh ? `${fresh} unread` : `From the ${business.name} contact form`}</small></div>
      {failed && <p className="notice bad">Can&apos;t load the messages. Is the website API online?</p>}
      {error && <p className="notice bad" role="alert">{error}</p>}
      {data && !data.ready && <p className="notice">The contact form isn&apos;t connected yet. Add <code>{business.api_key?.toUpperCase()}</code> to <code>.env</code> and to the website.</p>}
      {business.journal && data?.unread !== undefined && (
        <div className="row message-filters">
          <select aria-label="Kind of message" value={kind} onChange={(e) => { setKind(e.target.value); setLimit(STEP); }}>{KINDS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
          <select aria-label="Where it was sent from" value={source} onChange={(e) => { setSource(e.target.value); setLimit(STEP); }}>{SOURCES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
          <small>{data.total} {data.total === 1 ? "message" : "messages"}</small>
        </div>
      )}
      {data && (
        <section className="card flush first">
          {data.messages.length === 0 && <p className="muted pad">{kind || source ? "No messages like this." : "No messages yet."}</p>}
          <ul className="tasks">
            {data.messages.map((m) => (
              <li className="task" key={m.id}>
                <div className="task-body">
                  <div className="task-title">{m.name || m.email} {m.status === "new" && <span className="pill running">new</span>} {m.kind && <span className={`pill ${m.kind === "problem" ? "high" : ""}`}>{m.kind}</span>}</div>
                  <div className="muted"><a href={`mailto:${encodeURIComponent(m.email)}`}>{m.email}</a>{[m.phone, m.company, m.package, m.timeline, m.source && `from the ${m.source}`, m.app_version && `version ${m.app_version}`, m.device].filter(Boolean).map((v, i) => <span key={i}> · {v}</span>)} · {ago(m.created_at)}{m.uid && <> · <button className="view" onClick={() => setPerson(m.uid!)}>See this person</button></>}</div>
                  <p className="message">{m.message}</p>
                  {asking === m.id && <div className="notice"><b>Delete this message for good?</b><div className="row"><button onClick={() => act(remove(`/messages/${m.id}?business=${id}`))}>Yes, delete</button><button onClick={() => setAsking(null)}>Cancel</button></div></div>}
                </div>
                <button className="link" onClick={() => act(post(`/messages/${m.id}/status?business=${id}`, { status: m.status === "new" ? "read" : "new" }))}>{m.status === "new" ? "Mark read" : "Mark new"}</button>
                <button className="link" onClick={() => setAsking(m.id)}>Delete</button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {(data?.total ?? 0) > limit && <div className="row pager"><button onClick={() => setLimit(limit + STEP)}>Show more</button></div>}
      {person && <PersonDrawer key={person} uid={person} onClose={() => setPerson(null)} />}
    </>
  );
}
