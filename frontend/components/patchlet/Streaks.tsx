"use client";
import { useState } from "react";
import { post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";
import NotReady from "./NotReady";
import PersonDrawer from "./PersonDrawer";

type Leader = { uid: string; rank: number; nickname: string; days: number };

/** The leaderboard as people see it, and a way to take a nickname off it. */
export default function Streaks() {
  const [by, setBy] = useState<"current" | "longest">("current");
  const { data, failed, reload } = usePoll<{ people: Leader[] }>(`/patchlet/streaks?by=${by}`, 30000);
  const [asking, setAsking] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState("");
  const hide = async (uid: string) => {
    try { await post(`/patchlet/people/${encodeURIComponent(uid)}/hide-nickname`, {}); setAsking(""); setError(""); reload(); } catch { setError("That didn't work. Try again."); }
  };
  return (
    <>
      <div className="row between filters">
        <div className="row periods" role="group" aria-label="Order by">{([["current", "Current streak"], ["longest", "Longest streak"]] as const).map(([key, label]) => <button key={key} aria-pressed={key === by} onClick={() => setBy(key)}>{label}</button>)}</div>
        <small>The top 20, as people see it. Only those who joined.</small>
      </div>
      {failed && <NotReady />}
      {error && <p className="notice bad" role="alert">{error}</p>}
      {!data && !failed && <p className="muted">Loading…</p>}
      {data && data.people.length === 0 && <p className="empty">Nobody is on the leaderboard<small>People choose in the app whether to join.</small></p>}
      {data && data.people.length > 0 && (
        <table className="plain">
          <thead><tr><th>Rank</th><th>Nickname</th><th className="num">Days</th><th><span className="sr">Actions</span></th></tr></thead>
          <tbody>{data.people.map((p) => (
            <tr key={p.uid}>
              <td>{p.rank}</td><td><b>{p.nickname}</b></td><td className="num">{p.days}</td>
              <td className="num">{asking === p.uid
                ? <span className="row ask-hide">Hide this nickname? They must choose another one.<button onClick={() => hide(p.uid)}>Yes, hide</button><button onClick={() => setAsking("")}>Cancel</button></span>
                : <><button className="view" aria-label={`See who ${p.nickname} is`} onClick={() => setOpen(p.uid)}>Person</button><button className="view" aria-label={`Hide the nickname ${p.nickname}`} onClick={() => setAsking(p.uid)}>Hide nickname</button></>}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      {open && <PersonDrawer key={open} uid={open} onClose={() => setOpen(null)} />}
    </>
  );
}
