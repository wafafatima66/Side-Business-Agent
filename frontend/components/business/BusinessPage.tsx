"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import Content from "./Content";
import Messages from "./Messages";
import Numbers from "./Numbers";
import Shop from "./Shop";
import Todos from "./Todos";
import { BizName } from "@/components/ui";
import { Businesses, ONLINE } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** Everything about one business on one page: its numbers, its to-dos and its content. */
export default function BusinessPage() {
  const { business: id } = useParams<{ business: string }>();
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  if (failed && !biz) return <p className="notice bad">Can&apos;t reach the backend.{!ONLINE && " Is it running on port 8000?"}</p>;
  if (!biz) return <p className="muted">Loading…</p>;
  if (!biz[id]) return <p className="notice">There is no page here. <Link href="/">Go to the home page</Link></p>;
  const site = biz[id].site;
  const creates = biz[id].agents.length > 0;
  return (
    <>
      <header className="head">
        <div>
          <h1><BizName id={id} businesses={biz} /></h1>
          <p className="muted">{site ? <a href={site} target="_blank" rel="noreferrer">{site.replace(/^https?:\/\/(www\.)?/, "")}</a> : "No website"}</p>
        </div>
        <nav className="row jump" aria-label="On this page">{biz[id].shop && <a href="#earnings">Earnings</a>}{site && <a href="#analytics">Analytics</a>}<a href="#todo">To-do</a>{creates && <a href="#content">Content</a>}{biz[id].contact && <a href="#messages">Messages</a>}</nav>
      </header>
      {failed && <p className="notice bad">Can&apos;t reach the backend.</p>}
      {biz[id].shop && <Shop id={id} />}
      {site && <Numbers id={id} businesses={biz} />}
      <Todos id={id} businesses={biz} />
      {creates && <Content id={id} businesses={biz} />}
      {biz[id].contact && <Messages id={id} business={biz[id]} />}
    </>
  );
}
