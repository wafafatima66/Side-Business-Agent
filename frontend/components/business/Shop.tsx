"use client";
import { FormEvent, useState } from "react";
import { Product, ShopData, post, remove } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const money = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 2 });
const sum = <T,>(rows: T[], read: (row: T) => number) => rows.reduce((n, r) => n + read(r), 0);
const today = () => new Date().toLocaleDateString("en-CA"); // 2026-12-28, in your own time zone
const LOW_MARGIN = 10; // percent of the price

const costEach = (p: Product) => p.total_cost / p.quantity;
const profitEach = (p: Product) => p.sale_price - costEach(p);
const margin = (p: Product) => (p.sale_price ? (profitEach(p) / p.sale_price) * 100 : 0);
/** Money already earned, plus the full price for what is left, minus what it cost. */
const fullProfit = (p: Product) => p.earned + (p.quantity - p.sold) * p.sale_price - p.total_cost;

function SaleForm({ products, save, close }: { products: Product[]; save: (path: string, body: unknown) => Promise<string>; close: () => void }) {
  const open = products.filter((p) => p.quantity > p.sold);
  const [product, setProduct] = useState(open[0] ? String(open[0].id) : "");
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
  const [form, setForm] = useState<"" | "sale" | "product" | number>("");
  const [asking, setAsking] = useState<number | null>(null);
  const [error, setError] = useState("");
  const run = async (work: Promise<unknown>) => {
    try { await work; reload(); return ""; } catch (e) { return e instanceof Error ? e.message : "That didn't work"; }
  };
  const save = (path: string, body: unknown) => run(post(`/shop/${path}?business=${id}`, body));
  const drop = (path: string) => run(remove(`/shop/${path}?business=${id}`));

  const products = [...(data?.products ?? [])].sort((a, b) => fullProfit(b) - fullProfit(a));
  const sales = data?.sales ?? [];
  const spent = sum(products, (p) => p.total_cost), earned = sum(sales, (s) => s.amount);
  const other = sum(sales.filter((s) => s.product_id === null), (s) => s.amount);
  const possible = sum(products, fullProfit), gains = sum(products, (p) => Math.max(fullProfit(p), 0));
  const share = (p: Product) => (gains ? (Math.max(fullProfit(p), 0) / gains) * 100 : 0);
  const best = products[0], editing = products.find((p) => p.id === form);
  const numbers = [
    { label: "Spent", value: money(spent), note: "on all products" },
    { label: "Earned", value: money(earned), note: `${sum(products, (p) => p.sold)} of ${sum(products, (p) => p.quantity)} pieces sold` },
    earned < spent ? { label: "Still to earn back", value: money(spent - earned), note: "after that, it's all profit" } : { label: "Profit so far", value: money(earned - spent), note: "costs are earned back" },
    { label: "Profit if all is sold", value: money(possible + other), note: "the rest at full price" },
  ];

  return (
    <>
      <div className="section-head" id="earnings">
        <h2>Products and earnings</h2>
        <span className="row"><button onClick={() => setForm("product")}>Add product</button><button className="primary" disabled={!data} onClick={() => setForm("sale")}>Add earnings</button></span>
      </div>
      {failed && <p className="notice bad">Can&apos;t load the products. Is the website API online?</p>}
      {data && (
        <section className="card flush first">
          {form === "sale" && <SaleForm products={products} save={save} close={() => setForm("")} />}
          {form === "product" && <ProductForm save={save} drop={drop} close={() => setForm("")} />}
          {editing && <ProductForm key={editing.id} product={editing} save={save} drop={drop} close={() => setForm("")} />}
          {products.length === 0 && sales.length === 0 && <p className="muted pad">No products yet. Press Add product.</p>}
          {(products.length > 0 || sales.length > 0) && (
            <div className="pad">
              <dl className="keys">{numbers.map((n) => <div key={n.label}><dt>{n.label}</dt><dd>{n.value}</dd><small>{n.note}</small></div>)}</dl>
              {spent > 0 && <div className="goal"><div className={`goal-bar${earned >= spent ? " met" : ""}`} role="img" aria-label={`${Math.round((earned / spent) * 100)}% of the cost earned back`}><i style={{ width: `${Math.min((earned / spent) * 100, 100)}%` }} /></div><small>{Math.round((earned / spent) * 100)}% of your cost earned back</small></div>}
            </div>
          )}
          {products.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th>Product</th><th className="num">Sold</th><th className="num">Cost each</th><th className="num">Price</th><th className="num">Profit each</th><th className="num">Earned</th><th className="num">Profit if all sold</th><th /></tr></thead>
                <tbody>
                  {products.map((p) => (
                    <tr key={p.id}>
                      <td><b>{p.name}</b>{margin(p) < LOW_MARGIN && <div><span className="pill high">{profitEach(p) < 0 ? "sells at a loss" : "low profit"}</span></div>}</td>
                      <td className="num nowrap">{p.sold} of {p.quantity}</td>
                      <td className="num">{money(costEach(p))}</td>
                      <td className="num">{money(p.sale_price)}</td>
                      <td className="num nowrap"><span className={profitEach(p) < 0 ? "loss" : ""}>{money(profitEach(p))}</span> <small>({Math.round(margin(p))}%)</small></td>
                      <td className="num">{money(p.earned)}</td>
                      <td className="num"><span className={fullProfit(p) < 0 ? "loss" : ""}>{money(fullProfit(p))}</span><div className="share" aria-hidden><i style={{ width: `${share(p)}%` }} /></div></td>
                      <td><button className="link" aria-label={`Edit ${p.name}`} onClick={() => setForm(p.id)}>Edit</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {products.length > 1 && fullProfit(best) > 0 && <p className="muted pad"><b>{best.name}</b> brings {Math.round(share(best))}% of the possible profit. The percent next to &quot;Profit each&quot; is the part of the price you keep.</p>}
          {sales.length > 0 && (
            <details className="more" open>
              <summary>Earnings ({sales.length})</summary>
              {error && <p className="notice bad" role="alert">{error}</p>}
              <ul className="tasks">
                {sales.map((s) => (
                  <li className="task" key={s.id}>
                    <div className="task-body">
                      <div className="task-title">{s.product_id === null ? "Other income" : `${s.quantity} × ${products.find((p) => p.id === s.product_id)?.name ?? "Product"}`}</div>
                      <div className="muted">{s.date}{s.note && ` · ${s.note}`}</div>
                    </div>
                    <b className="num">{money(s.amount)}</b>
                    {asking === s.id
                      ? <span className="row"><button onClick={async () => { setError(await drop(`sales/${s.id}`)); setAsking(null); }}>Yes, delete</button><button onClick={() => setAsking(null)}>Cancel</button></span>
                      : <button className="link" onClick={() => setAsking(s.id)}>Delete</button>}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </section>
      )}
    </>
  );
}
