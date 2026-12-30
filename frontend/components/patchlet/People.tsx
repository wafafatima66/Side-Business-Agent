"use client";
import { useEffect, useState } from "react";
import { PatchletPerson, ago } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";
import NotReady from "./NotReady";
import PersonDrawer, { onDate } from "./PersonDrawer";

const COLUMNS: { key: keyof PatchletPerson; label: string; number?: boolean }[] = [
  { key: "name", label: "Name" }, { key: "email", label: "Email" }, { key: "joined", label: "Joined" }, { key: "last_seen", label: "Last seen" },
  { key: "pages", label: "Pages", number: true }, { key: "downloads", label: "Downloads", number: true }, { key: "current", label: "Streak", number: true }, { key: "longest", label: "Longest", number: true },
];
const SIZE = 50;

export default function People() {
  const [typed, setTyped] = useState("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<{ key: string; down: boolean }>({ key: "last_seen", down: true });
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { const wait = setTimeout(() => { setSearch(typed); setPage(0); }, 300); return () => clearTimeout(wait); }, [typed]);
  const { data, failed } = usePoll<{ total: number; people: PatchletPerson[] }>(`/patchlet/people?${new URLSearchParams({ search, sort: sort.key, down: String(sort.down), limit: String(SIZE), offset: String(page * SIZE) })}`, 30000);
  const by = (key: string) => { setSort({ key, down: sort.key === key ? !sort.down : key !== "name" && key !== "email" }); setPage(0); };
  return (
    <>
      <div className="row between filters">
        <input type="search" className="search" placeholder="Search a name or email" aria-label="Search a name or email" value={typed} onChange={(e) => setTyped(e.target.value)} />
        {data && <small>{data.total.toLocaleString()} {data.total === 1 ? "person" : "people"}</small>}
      </div>
      {failed && <NotReady />}
      {!data && !failed && <p className="muted">Loading…</p>}
      {data && data.people.length === 0 && <p className="empty">{search ? "Nobody found" : "Nobody yet"}<small>{search ? "Try another name or email." : "People appear here when they log in to the app."}</small></p>}
      {data && data.people.length > 0 && (
        <div className="scroll">
          <table className="plain people">
            <thead><tr>{COLUMNS.map((c) => (
              <th key={c.key} className={c.number ? "num" : ""} aria-sort={sort.key === c.key ? (sort.down ? "descending" : "ascending") : undefined}>
                <button className="sort" onClick={() => by(c.key)}>{c.label}<span aria-hidden>{sort.key === c.key ? (sort.down ? " ↓" : " ↑") : ""}</span></button>
              </th>
            ))}</tr></thead>
            <tbody>{data.people.map((p) => (
              <tr key={p.uid}>
                <td className="cut" title={p.name}><button className="view" onClick={() => setOpen(p.uid)}>{p.name || "No name"}</button></td><td className="cut" title={p.email}>{p.email || "–"}</td>
                <td className="nowrap">{onDate(p.joined)}</td><td className="nowrap">{ago(p.last_seen)}</td>
                <td className="num">{p.pages.toLocaleString()}</td><td className="num">{p.downloads.toLocaleString()}</td><td className="num">{p.current}</td><td className="num">{p.longest}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {data && data.total > SIZE && (
        <div className="row pager"><button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button><small>Page {page + 1} of {Math.ceil(data.total / SIZE)}</small><button disabled={(page + 1) * SIZE >= data.total} onClick={() => setPage(page + 1)}>Next</button></div>
      )}
      {open && <PersonDrawer key={open} uid={open} onClose={() => setOpen(null)} />}
    </>
  );
}
