"use client";
import { useState } from "react";
import CreateButtons from "@/components/CreateButtons";
import Drawer from "@/components/Drawer";
import { Media, Output } from "@/components/ui";
import { Businesses, ContentItem, ago } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const TABS = [["pending", "Drafts"], ["posted", "Published"], ["rejected", "Rejected"]] as const;

export default function Content({ id, businesses }: { id: string; businesses: Businesses }) {
  const { data: items, reload } = usePoll<ContentItem[]>("/content?limit=300");
  const [tab, setTab] = useState<string>("pending");
  const [open, setOpen] = useState<number | null>(null);
  const all = (items ?? []).filter((i) => i.business === id);
  const shown = all.filter((i) => i.status === tab);
  const item = items?.find((i) => i.id === open);

  return (
    <>
      <div className="section-head" id="content">
        <h2>Content</h2>
        <div className="create"><CreateButtons id={id} businesses={businesses} onClose={reload} /></div>
      </div>
      <div className="tabs">
        {TABS.map(([k, label]) => (
          <button key={k} className={tab === k ? "active" : ""} aria-pressed={tab === k} onClick={() => setTab(k)}>{label} <span>{all.filter((i) => i.status === k).length}</span></button>
        ))}
      </div>
      {items && shown.length === 0 && <p className="muted">{tab === "pending" ? "No drafts. Use the create button above to make one." : "Nothing here yet."}</p>}
      <div className="grid">
        {shown.map((i) => (
          <button key={i.id} className="card tile" onClick={() => setOpen(i.id)}>
            {i.media_path ? <Media path={i.media_path} /> : <span className="paper">{i.caption?.slice(0, 260) ?? i.url}</span>}
            <b>{i.title}</b>
            <small>{i.kind === "blog_post" ? "Blog" : i.kind === "video" ? "Video" : "Instagram"} · {ago(i.created_at)}</small>
          </button>
        ))}
      </div>
      {item && <Drawer title={item.kind === "blog_post" ? "Blog post" : item.kind === "video" ? "Video" : "Instagram post"} onClose={() => setOpen(null)}><Output item={item} businesses={businesses} onChange={reload} /></Drawer>}
    </>
  );
}
