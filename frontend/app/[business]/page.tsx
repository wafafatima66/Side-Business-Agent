"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import Content from "@/components/business/Content";
import Messages from "@/components/business/Messages";
import Numbers from "@/components/business/Numbers";
import Todos from "@/components/business/Todos";
import { BizName } from "@/components/ui";
import { Businesses } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** Everything about one business on one page: its numbers, its to-dos and its content. */
export default function BusinessPage() {
  const { business: id } = useParams<{ business: string }>();
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  if (failed && !biz) return <p className="notice bad">Can&apos;t reach the backend. Is it running on port 8000?</p>;
  if (!biz) return <p className="muted">Loading…</p>;
  if (!biz[id]) return <p className="notice">There is no page here. <Link href="/">Go to the overview</Link></p>;
  const site = biz[id].site;
  return (
    <>
      <header className="head">
        <div>
          <h1><BizName id={id} businesses={biz} /></h1>
          <p className="muted">{site ? <a href={site} target="_blank" rel="noreferrer">{site.replace(/^https?:\/\/(www\.)?/, "")}</a> : "No website"}</p>
        </div>
        <nav className="row jump" aria-label="On this page"><a href="#analytics">Analytics</a><a href="#todo">To-do</a><a href="#content">Content</a>{biz[id].contact && <a href="#messages">Messages</a>}</nav>
      </header>
      {failed && <p className="notice bad">Can&apos;t reach the backend.</p>}
      <Numbers id={id} businesses={biz} />
      <Todos id={id} businesses={biz} />
      <Content id={id} businesses={biz} />
      {biz[id].contact && <Messages id={id} />}
    </>
  );
}
