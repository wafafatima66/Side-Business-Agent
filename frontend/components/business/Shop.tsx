"use client";
import { FormEvent, useState } from "react";
import KeyMetrics, { KeyMetric, Periods, daysAgo } from "@/components/business/KeyMetrics";
import { COLORS } from "@/components/ui";
import { Product, Sale, ShopData, post, remove } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const money = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 2 });
const sum = <T,>(rows: T[], read: (row: T) => number) => rows.reduce((n, r) => n + read(r), 0);
const today = () => new Date().toLocaleDateString("en-CA"); // 2026-12-28, in your own time zone

const costEach = (p: Product) => p.total_cost / p.quantity;
const earnedIn = (data: ShopData) => sum(data.sales, (s) => s.amount);

/** Home: only what was earned. */
export function ShopHome({ id }: { id: string }) {
  const { data, failed } = usePoll<ShopData>(`/shop?business=${id}`, 30000);
  const month = today().slice(0, 7);
  return (
    <dl className="keys">
      <div><dt>Earned</dt><dd>{data ? money(earnedIn(data)) : "–"}</dd><small>{data ? "since the start" : failed ? "can't load" : "loading"}</small></div>
      <div><dt>Earned this month</dt><dd>{data ? money(sum(data.sales.filter((s) => s.date.startsWith(month)), (s) => s.amount)) : "–"}</dd><small>{new Date().toLocaleDateString("en", { month: "long" })}</small></div>
    </dl>
  );
}

/** Sales of a period next to the period before, up to today. */
function salesMetrics(sales: Sale[], days: number): KeyMetric[] {
  const totals = (from: number) => sales.filter((s) => s.date > daysAgo(from + days) && s.date <= daysAgo(from));
  const [now, before] = [totals(0), totals(days)];
  return ([["earned", "Earned", (s: Sale) => s.amount], ["pieces", "Pieces sold", (s: Sale) => (s.product_id === null ? 0 : s.quantity)], ["sales", "Sales", () => 1]] as [string, string, (s: Sale) => number][])
    .map(([key, label, read]) => {
      const perDay = new Map<string, number>();
      for (const s of sales) perDay.set(s.date, (perDay.get(s.date) ?? 0) + read(s));
      return { key, label, value: sum(now, read), before: sum(before, read), daily: [...perDay].map(([date, value]) => ({ date, value })), late: 0 };
    });
}

function SaleForm({ products, start, save, close }: { products: Product[]; start?: number; save: (path: string, body: unknown) => Promise<string>; close: () => void }) {
  const open = products.filter((p) => p.quantity > p.sold);
  const [product, setProduct] = useState(String(start ?? open[0]?.id ?? ""));
  const [quantity, setQuantity] = useState("1");
  const [amount, setAmount] = useState(""); // empty means the normal price
  const [date, setDate] = useState(today());
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const chosen = open.find((p) => String(p.id) === product);
  const normal = chosen ? Math.round(chosen.sale_price * Number(quantity || 0) * 100) / 100 : undefined;
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    const problem = await save("sales", { product_id: chosen?.id ?? null, quantity: chosen ? Number(quantity) : 1, amount: amount ? Number(amount) : normal, date, note });
    setBusy(false);
    if (problem) setError(problem); else close();
  };
  return (
    <form className="shop-form pad" onSubmit={submit}>
      <label>What was sold<select value={product} onChange={(e) => { setProduct(e.target.value); setAmount(""); }}>{open.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.quantity - p.sold} left)</option>)}<option value="">Other income</option></select></label>
      {chosen && <label>How many<input type="number" min={1} max={chosen.quantity - chosen.sold} required value={quantity} onChange={(e) => setQuantity(e.target.value)} /></label>}
      <label>Money received<input type="number" min={0.01} step="any" required={!normal} placeholder={normal ? String(normal) : ""} value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
      <label>Date<input type="date" required value={date} onChange={(e) => setDate(e.target.value)} /></label>
      <label>Note (optional)<input maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>
      <div className="row"><button className="primary" disabled={busy}>Save</button><button type="button" onClick={close}>Cancel</button></div>
      {error && <p className="notice bad" role="alert">{error}</p>}
    </form>
  );
}

function ProductForm({ product, save, close, drop }: { product?: Product; save: (path: string, body: unknown) => Promise<string>; close: () => void; drop: (path: string) => Promise<string> }) {
  const [v, setV] = useState({ name: product?.name ?? "", total_cost: String(product?.total_cost ?? ""), quantity: String(product?.quantity ?? ""), sale_price: String(product?.sale_price ?? "") });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const finish = async (work: Promise<string>) => { setBusy(true); const problem = await work; setBusy(false); if (problem) setError(problem); else close(); };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    finish(save(product ? `products/${product.id}` : "products", { name: v.name, total_cost: Number(v.total_cost), quantity: Number(v.quantity), sale_price: Number(v.sale_price) }));
  };
  const field = (key: keyof typeof v, label: string, more = {}) => <label>{label}<input required value={v[key]} onChange={(e) => setV({ ...v, [key]: e.target.value })} {...more} /></label>;
  return (
    <form className="shop-form pad" onSubmit={submit}>
      {field("name", "Product name", { maxLength: 200 })}
      {field("total_cost", "Total cost, all pieces", { type: "number", min: 0, step: "any" })}
      {field("quantity", "Quantity bought", { type: "number", min: 1 })}
      {field("sale_price", "Sale price, one piece", { type: "number", min: 0, step: "any" })}
      <div className="row">
        <button className="primary" disabled={busy}>Save</button><button type="button" onClick={close}>Cancel</button>
        {product && product.sold === 0 && (asking
          ? <button type="button" disabled={busy} onClick={() => finish(drop(`products/${product.id}`))}>Yes, delete it</button>
          : <button type="button" className="link" onClick={() => setAsking(true)}>Delete</button>)}
      </div>
      {error && <p className="notice bad" role="alert">{error}</p>}
    </form>
  );
}

/** What was bought, what it earned so far, and what is still to come. */
export default function Shop({ id }: { id: string }) {
  const { data, reload, failed } = usePoll<ShopData>(`/shop?business=${id}`, 15000);
  const [form, setForm] = useState<{ open: "sale" | "add" | "edit"; id?: number } | null>(null);
  const [asking, setAsking] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [days, setDays] = useState(30);
  const run = async (work: Promise<unknown>) => {
    try { await work; reload(); return ""; } catch (e) { return e instanceof Error ? e.message : "That didn't work"; }
  };
  const save = (path: string, body: unknown) => run(post(`/shop/${path}?business=${id}`, body));
  const drop = (path: string) => run(remove(`/shop/${path}?business=${id}`));

  const products = [...(data?.products ?? [])].sort((a, b) => Number(a.sold === a.quantity) - Number(b.sold === b.quantity) || a.id - b.id); // sold out last
  const sales = data?.sales ?? [];
  const editing = form?.open === "edit" ? products.find((p) => p.id === form.id) : undefined;
  const close = () => setForm(null);
  const earned = data ? earnedIn(data) : 0;
  const waiting = sum(products, (p) => (p.quantity - p.sold) * p.sale_price);
  const spent = sum(products, (p) => p.total_cost);

  return (
    <>
      <div className="row between filters">
        <Periods options={[7, 30, 90]} days={days} onChange={setDays} />
        <span className="row"><button disabled={!data} onClick={() => setForm({ open: "add" })}>+ Add product</button><button className="primary" disabled={!data} onClick={() => setForm({ open: "sale" })}>+ Add earnings</button></span>
      </div>
      {failed && <p className="notice bad">Can&apos;t load the products. Is the website API online?</p>}
      {data && (
        <>
          {form?.open === "sale" && <SaleForm key={form.id} products={products} start={form.id} save={save} close={close} />}
          {form?.open === "add" && <ProductForm save={save} drop={drop} close={close} />}
          {editing && <ProductForm key={editing.id} product={editing} save={save} drop={drop} close={close} />}
          <div className="report">
          <div className="report-main">
          <KeyMetrics metrics={salesMetrics(sales, days)} days={days} color={COLORS[id]} none="No sales in this period" />
          {error && <p className="notice bad" role="alert">{error}</p>}
          <section><h2>Products</h2>
          {products.length === 0 ? <p className="empty">No products yet<small>Press Add product to start.</small></p> : (
            <div className="scroll">
              <table className="plain">
                <thead><tr><th>Product</th><th>Sold</th><th className="num">Cost each</th><th className="num">Price</th><th className="num">Earned</th><th><span className="sr">Actions</span></th></tr></thead>
                <tbody>
                  {products.map((p) => (
                    <tr key={p.id}>
                      <td><b>{p.name}</b></td>
                      <td className="sold">{p.sold === p.quantity ? <span className="pill succeeded">Sold out</span> : `${p.sold} of ${p.quantity}`}<div className="bar" aria-hidden><i style={{ width: `${(p.sold / p.quantity) * 100}%` }} /></div></td>
                      <td className="num">{money(costEach(p))}</td>
                      <td className="num">{money(p.sale_price)}</td>
                      <td className="num"><b>{money(p.earned)}</b></td>
                      <td className="nowrap num">{p.sold < p.quantity && <button className="view" aria-label={`Add a sale of ${p.name}`} onClick={() => setForm({ open: "sale", id: p.id })}>Add sale</button>}<button className="view" aria-label={`Edit ${p.name}`} onClick={() => setForm({ open: "edit", id: p.id })}>Edit</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}</section>
          <section><h2>Sales</h2>
          {sales.length === 0 ? <p className="empty">No sales yet<small>Sales will appear here once you add them.</small></p> : (
            <div className="scroll">
              <table className="plain">
                <thead><tr><th>Date</th><th>What was sold</th><th>Note</th><th className="num">Amount</th><th><span className="sr">Actions</span></th></tr></thead>
                <tbody>
                  {sales.map((s) => (
                    <tr key={s.id}>
                      <td className="nowrap">{new Date(`${s.date}T00:00`).toLocaleDateString("en", { month: "short", day: "numeric", year: "numeric" })}</td>
                      <td>{s.product_id === null ? "Other income" : `${s.quantity} × ${products.find((p) => p.id === s.product_id)?.name ?? "Product"}`}</td>
                      <td className="muted">{s.note || "–"}</td>
                      <td className="num"><b>{money(s.amount)}</b></td>
                      <td className="nowrap num">{asking === s.id
                        ? <><button className="view" onClick={async () => { setError(await drop(`sales/${s.id}`)); setAsking(null); }}>Yes, delete</button><button className="view" onClick={() => setAsking(null)}>Cancel</button></>
                        : <button className="view" onClick={() => setAsking(s.id)}>Delete</button>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}</section>
          </div>
          <aside className="report-side">
            <h3>Since the start</h3>
            <div className="split" aria-hidden><i className="in" style={{ flexGrow: earned }} /><i style={{ flexGrow: waiting || (earned ? 0 : 1) }} /></div>
            <dl className="lines">
              <div><dt><i className="swatch in" aria-hidden />Earned</dt><dd>{money(earned)}</dd></div>
              <div><dt><i className="swatch" aria-hidden />Still in stock</dt><dd>{money(waiting)}</dd></div>
              <div><dt>Pieces left</dt><dd>{sum(products, (p) => p.quantity - p.sold)} of {sum(products, (p) => p.quantity)}</dd></div>
              <div><dt>Spent on products</dt><dd>{money(spent)}</dd></div>
              <div><dt>Profit if all is sold</dt><dd>{money(earned + waiting - spent)}</dd></div>
            </dl>
            <p className="muted">&quot;Still in stock&quot; is what the pieces you have left bring in at your prices.</p>
          </aside>
          </div>
        </>
      )}
    </>
  );
}
