"use client";
import { useState } from "react";
import { Business, ContactMessage, ago, post, remove } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** What people sent through the website's contact form. */
export default function Messages({ id, business }: { id: string; business: Business }) {
  const { data, reload, failed } = usePoll<{ ready: boolean; messages: ContactMessage[] }>(`/messages?business=${id}`, 15000);
  const [asking, setAsking] = useState<number | null>(null);
  const [error, setError] = useState("");
  const act = async (work: Promise<unknown>) => {
    try { await work; setError(""); setAsking(null); reload(); } catch { setError("That didn't work. Is the backend running?"); }
  };
  const fresh = data?.messages.filter((m) => m.status === "new").length ?? 0;
  return (
    <>
      <div className="section-head" id="messages"><h2>Messages</h2><small>{fresh ? `${fresh} new` : `From the ${business.name} contact form`}</small></div>
      {failed && <p className="notice bad">Can&apos;t load the messages. Is the website API online?</p>}
      {error && <p className="notice bad" role="alert">{error}</p>}
      {data && !data.ready && <p className="notice">The contact form isn&apos;t connected yet. Add <code>{business.api_key?.toUpperCase()}</code> to <code>.env</code> and to the website.</p>}
      {data && (
        <section className="card flush first">
          {data.messages.length === 0 && <p className="muted pad">No messages yet.</p>}
          <ul className="tasks">
            {data.messages.map((m) => (
              <li className="task" key={m.id}>
                <div className="task-body">
                  <div className="task-title">{m.name || m.email} {m.status === "new" && <span className="pill running">new</span>}</div>
                  <div className="muted"><a href={`mailto:${encodeURIComponent(m.email)}`}>{m.email}</a>{[m.phone, m.company, m.package, m.timeline].filter(Boolean).map((v, i) => <span key={i}> · {v}</span>)} · {ago(m.created_at)}</div>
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
    </>
  );
}
