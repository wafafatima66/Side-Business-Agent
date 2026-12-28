"use client";
import Link from "next/link";
import { AppHome, SiteHome } from "@/components/business/Numbers";
import { ShopHome } from "@/components/business/Shop";
import { BizName } from "@/components/ui";
import { Analytics, Businesses, Costs, ONLINE, modelName, usd } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** The few numbers that matter for each business, and what the AI cost. Everything else is on the business's own page. */
export default function Home() {
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  const { data: analytics } = usePoll<Analytics>("/analytics");
  const { data: costs } = usePoll<Costs>("/costs", 15000);
  const now = new Date();
  const answered = costs?.models_used[0]?.model;
  return (
    <>
      <h1 className="today">{now.toLocaleDateString("en", { weekday: "long" })}, <span>{now.toLocaleDateString("en", { month: "long", day: "numeric" })}</span></h1>
      {failed && <p className="notice bad">Can&apos;t reach the backend.{!ONLINE && " Is it running on port 8000?"}</p>}
      <h2 className="ruled">Your overview</h2>
      <div className="overview">
        <section className="well tiles">
          {Object.entries(biz ?? {}).map(([id, b]) => (
            <div className="well-card" key={id}>
              <div className="row between"><h3><BizName id={id} businesses={biz} /></h3><Link className="view" href={`/${id}`} aria-label={`View ${b.name}`}>View</Link></div>
              {b.shop ? <ShopHome id={id} /> : b.play_package ? <AppHome data={analytics?.[id]} /> : <SiteHome id={id} data={analytics?.[id]} />}
            </div>
          ))}
        </section>
        {costs && (
          <section className="well side">
            <h3>AI cost</h3>
            <p className="big">{usd(costs.month_total_usd)}</p>
            <p className="muted">this month · {usd(costs.all_total_usd)} since the start</p>
            <h3>AI we use</h3>
            <dl className="lines">
              {answered && <div><dt>Wrote the latest answer</dt><dd>{modelName(answered)}</dd></div>}
              <div><dt>First choice</dt><dd>{modelName(costs.model)}</dd></div>
              <div><dt>Service</dt><dd>{costs.provider === "openrouter" ? "OpenRouter" : costs.provider}</dd></div>
            </dl>
            {answered && answered !== costs.model && <p className="muted">When the first choice is busy, a backup model answers.</p>}
            <Link className="view" href="/activity">See each run</Link>
          </section>
        )}
      </div>
    </>
  );
}
