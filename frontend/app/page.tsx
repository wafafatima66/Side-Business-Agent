"use client";
import Link from "next/link";
import { KeyNumbers } from "@/components/business/Numbers";
import { ShopNumbers } from "@/components/business/Shop";
import { BizName } from "@/components/ui";
import { Analytics, Businesses, Costs, ONLINE } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** One card per business: its main numbers. Then how much AI was used. Everything else is on the business's own page. */
export default function Home() {
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  const { data: analytics } = usePoll<Analytics>("/analytics");
  const { data: costs } = usePoll<Costs>("/costs", 15000);
  const tokens = (id: string) => (costs?.breakdown ?? []).filter((r) => r.business === id).reduce((n, r) => n + r.tokens, 0);
  const users = Object.keys(biz ?? {}).filter((id) => tokens(id) > 0);
  return (
    <>
      <header className="head"><h1>Your businesses</h1>{costs && <a className="chip" href="#ai-use">{costs.month_tokens.toLocaleString()} AI tokens this month</a>}</header>
      {failed && <p className="notice bad">Can&apos;t reach the backend.{!ONLINE && " Is it running on port 8000?"}</p>}
      <section className="homes">
        {Object.entries(biz ?? {}).map(([id, b]) => (
          <div className="card home" key={id}>
            <div className="row between"><h2><BizName id={id} businesses={biz} /></h2><Link className="btn" href={`/${id}`}>Open</Link></div>
            {b.shop ? <ShopNumbers id={id} /> : analytics?.[id] ? <KeyNumbers data={analytics[id]} /> : <p className="muted">Loading…</p>}
          </div>
        ))}
      </section>
      {costs && (
        <section className="card ai-use" id="ai-use">
          <div className="row between"><h2>AI use</h2><Link href="/activity">See each run</Link></div>
          <dl className="keys">
            <div><dt>Tokens</dt><dd>{costs.month_tokens.toLocaleString()}</dd><small>this month</small></div>
            <div><dt>Tokens</dt><dd>{costs.all_tokens.toLocaleString()}</dd><small>since the start</small></div>
            <div><dt>Cost</dt><dd>${costs.month_total_usd.toFixed(2)}</dd><small>this month</small></div>
          </dl>
          {users.length > 0 && <p className="muted row">{users.map((id) => <span key={id}><BizName id={id} businesses={biz} /> {tokens(id).toLocaleString()}</span>)}</p>}
        </section>
      )}
    </>
  );
}
