"use client";
import Drawer from "@/components/Drawer";
import { PatchletPersonDetail, ago, asDate } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

export const onDate = (utc: string) => asDate(utc).toLocaleDateString("en", { dateStyle: "medium" });
const NAMES: Record<string, string> = { image: "image", pdf: "PDF", book: "book", print: "print", share: "share" };

/** One person and what they did on each day. Their journal stays private: it is never sent here. */
export default function PersonDrawer({ uid, onClose }: { uid: string; onClose: () => void }) {
  const { data, failed } = usePoll<PatchletPersonDetail>(`/patchlet/people/${encodeURIComponent(uid)}`, 30000);
  const facts: [string, React.ReactNode][] = data ? [
    ["Email", data.email ? <a href={`mailto:${encodeURIComponent(data.email)}`}>{data.email}</a> : "–"], ["Joined", onDate(data.joined)], ["Last seen", ago(data.last_seen)],
    ["Current streak", `${data.current_streak} days`], ["Longest streak", `${data.longest_streak} days`], ["Days with a page", data.total_days],
    ["Leaderboard", data.nickname_blocked ? `"${data.nickname}" is hidden` : data.on_leaderboard ? `as "${data.nickname}"` : "not joined"], ["Messages", data.messages],
  ] : [];
  return (
    <Drawer title={data ? data.name || data.email || "No name" : "Person"} onClose={onClose}>
      {!data && <p className={failed ? "notice bad" : "muted"}>{failed ? "Can't load this person. Maybe they deleted their account." : "Loading…"}</p>}
      {data && (
        <>
          <dl className="lines">{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
          <h2 className="activity-head">Activity</h2>
          {data.days.length === 0 && <p className="muted">Nothing yet.</p>}
          {data.days.length > 0 && (
            <table className="plain">
              <thead><tr><th>Day</th><th className="num">Pages made</th><th>Downloads</th></tr></thead>
              <tbody>{data.days.map((d) => <tr key={d.day}><td className="nowrap">{d.day}</td><td className="num">{d.pages || "–"}</td><td>{Object.entries(d.downloads).filter(([, n]) => n).map(([kind, n]) => `${n} ${NAMES[kind]}`).join(", ") || "–"}</td></tr>)}</tbody>
            </table>
          )}
        </>
      )}
    </Drawer>
  );
}
