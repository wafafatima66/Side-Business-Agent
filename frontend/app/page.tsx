"use client";
import Link from "next/link";
import { KeyNumbers } from "@/components/business/Numbers";
import CreateButtons from "@/components/CreateButtons";
import { BizName } from "@/components/ui";
import { Analytics, Businesses, ONLINE } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** One card per business: its main numbers and what you can create. Everything else is on the business's own page. */
export default function Home() {
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  const { data: analytics } = usePoll<Analytics>("/analytics");
  return (
    <>
      <header className="head"><h1>Your businesses</h1></header>
      {failed && <p className="notice bad">Can&apos;t reach the backend.{!ONLINE && " Is it running on port 8000?"}</p>}
      <section className="homes">
        {Object.entries(biz ?? {}).map(([id, b]) => (
          <div className="card home" key={id}>
            <div className="row between"><h2><BizName id={id} businesses={biz} /></h2><Link className="btn" href={`/${id}`}>Open</Link></div>
            {analytics?.[id] ? <KeyNumbers data={analytics[id]} /> : <p className="muted">Loading…</p>}
            {b.agents.length > 0 && <CreateButtons id={id} businesses={biz!} />}
          </div>
        ))}
      </section>
    </>
  );
}
