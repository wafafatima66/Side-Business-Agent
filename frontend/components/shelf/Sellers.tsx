"use client";
import { useEffect, useState } from "react";
import NotReady from "@/components/patchlet/NotReady";
import { ShelfSellers, ago, asDate } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const SIZE = 50;
const onDate = (utc: string) => asDate(utc).toLocaleDateString("en", { dateStyle: "medium" });

/** Product Shelf's sellers, their shops, and who asked for more products. */
export default function Sellers({ site }: { site: string }) {
  const [typed, setTyped] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  useEffect(() => { const wait = setTimeout(() => { setSearch(typed); setPage(0); }, 300); return () => clearTimeout(wait); }, [typed]);
  const { data, failed } = usePoll<ShelfSellers>(`/product-shelf/sellers?${new URLSearchParams({ search, limit: String(SIZE), offset: String(page * SIZE) })}`, 30000);
  if (!data) return failed ? <NotReady who="Product Shelf's sellers" /> : <p className="muted">Loading…</p>;
  const keys: [string, number][] = [["Sellers", data.sellers], ["New in 7 days", data.new_this_week], ["Shops with products", data.with_products], ["Products", data.products]];
  return (
    <>
      {failed && <NotReady who="Product Shelf's sellers" />}
      <dl className="keys sellers">{keys.map(([label, n]) => <div key={label}><dt>{label}</dt><dd>{n.toLocaleString()}</dd></div>)}</dl>
      {data.sellers === 0 && <p className="empty">No sellers here yet<small>They appear once Product Shelf saves here instead of in Neon.</small></p>}
      {data.sellers > 0 && (
        <>
          <div className="row between filters">
            <input type="search" className="search" placeholder="Search a shop or email" aria-label="Search a shop or email" value={typed} onChange={(e) => setTyped(e.target.value)} />
            <small>{data.found.toLocaleString()} {data.found === 1 ? "seller" : "sellers"}</small>
          </div>
          {data.found === 0 && <p className="empty">Nobody found<small>Try another shop or email.</small></p>}
          {data.found > 0 && (
            <div className="scroll">
              <table className="plain people">
                <thead><tr><th>Shop</th><th>Email</th><th>Joined</th><th>Last change</th><th className="num">Products</th></tr></thead>
                <tbody>{data.people.map((p) => (
                  <tr key={p.id}>
                    <td className="cut" title={p.name ?? ""}>{p.slug ? <a href={`${site}/${p.slug}`} target="_blank" rel="noreferrer">{p.name || p.slug}</a> : "No shop yet"}</td>
                    <td className="cut" title={p.email}>{p.email}</td><td className="nowrap">{onDate(p.joined)}</td><td className="nowrap">{p.changed ? ago(p.changed) : "–"}</td>
                    <td className="num">{p.products} of {data.max_products}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
          {data.found > SIZE && (
            <div className="row pager"><button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button><small>Page {page + 1} of {Math.ceil(data.found / SIZE)}</small><button disabled={(page + 1) * SIZE >= data.found} onClick={() => setPage(page + 1)}>Next</button></div>
          )}
        </>
      )}
      {data.requests.length > 0 && (
        <>
          <h2 className="activity-head">Asked for more products</h2>
          <div className="scroll">
            <table className="plain people">
              <thead><tr><th>Shop</th><th>Email</th><th>When</th><th>Wants</th><th>Note</th></tr></thead>
              <tbody>{data.requests.map((r) => (
                <tr key={r.id}><td className="cut" title={r.shop_name}>{r.shop_name || r.shop_slug || "–"}</td><td className="cut" title={r.email}><a href={`mailto:${encodeURIComponent(r.email)}`}>{r.email}</a></td>
                  <td className="nowrap">{onDate(r.created_at)}</td><td className="nowrap">{r.wanted || "–"}</td><td className="note">{r.note || "–"}</td></tr>
              ))}</tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
