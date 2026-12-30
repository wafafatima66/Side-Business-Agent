"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Content from "./Content";
import Messages from "./Messages";
import Numbers from "./Numbers";
import Shop from "./Shop";
import Todos from "./Todos";
import Overview from "@/components/patchlet/Overview";
import People from "@/components/patchlet/People";
import Streaks from "@/components/patchlet/Streaks";
import Sellers from "@/components/shelf/Sellers";
import { Businesses, ONLINE, Task } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** The open tab is in the address (#todo), so it survives a refresh and the back button. */
function useHash() {
  const [hash, setHash] = useState("");
  useEffect(() => {
    const read = () => setHash(window.location.hash.slice(1));
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  return hash;
}

/** Everything about one business: its numbers, to-dos, content and messages, each in its own tab. */
export default function BusinessPage() {
  const { business: id } = useParams<{ business: string }>();
  const { data: tasks } = usePoll<Task[]>("/tasks", 15000);
  const hash = useHash();
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  if (failed && !biz) return <p className="notice bad">Can&apos;t reach the backend.{!ONLINE && " Is it running on port 8000?"}</p>;
  if (!biz) return <p className="muted">Loading…</p>;
  if (!biz[id]) return <p className="notice">There is no page here. <Link href="/">Go to the home page</Link></p>;
  const { site, shop, contact, agents, name, journal, sellers } = biz[id];
  const open = tasks?.filter((t) => t.business === id && t.status === "open").length;
  const tabs: [string, string, number?][] = [
    ...(journal ? [["overview", "Overview"], ["people", "People"], ["streaks", "Streaks"]] as [string, string][] : []),
    ...(shop ? [["earnings", "Earnings"] as [string, string]] : []), ...(site ? [["analytics", "Analytics"] as [string, string]] : []), ...(sellers ? [["sellers", "Sellers"] as [string, string]] : []), ["todo", "To-do", open],
    ...(agents.length ? [["content", "Content"] as [string, string]] : []), ...(contact ? [["messages", "Messages"] as [string, string]] : []),
  ];
  const tab = tabs.some(([key]) => key === hash) ? hash : tabs[0][0];
  return (
    <>
      <header className="page-head">
        <h1>{name}</h1>
        {site && <a className="btn" href={site} target="_blank" rel="noreferrer">{site.replace(/^https?:\/\/(www\.)?/, "")} ↗</a>}
      </header>
      <nav className="tabs page-tabs" aria-label={name}>
        {tabs.map(([key, label, count]) => <a key={key} href={`#${key}`} className={key === tab ? "active" : ""} aria-current={key === tab ? "page" : undefined}>{label}{!!count && <span> {count}</span>}</a>)}
      </nav>
      {failed && <p className="notice bad">Can&apos;t reach the backend.</p>}
      {tab === "overview" && <Overview />}
      {tab === "people" && <People />}
      {tab === "streaks" && <Streaks />}
      {tab === "sellers" && <Sellers site={site ?? ""} />}
      {tab === "earnings" && <Shop id={id} />}
      {tab === "analytics" && <Numbers id={id} businesses={biz} />}
      {tab === "todo" && <Todos id={id} businesses={biz} />}
      {tab === "content" && <Content id={id} businesses={biz} />}
      {tab === "messages" && <Messages id={id} business={biz[id]} />}
    </>
  );
}
