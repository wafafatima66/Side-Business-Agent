"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { COLORS } from "@/components/ui";
import { Businesses, ONLINE, Task, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const ICONS = {
  overview: "M4 11l8-7 8 7v9H4zM10 20v-6h4v6",
  connections: "M10 14l4-4M8 11l-2 2a3.5 3.5 0 005 5l2-2M16 13l2-2a3.5 3.5 0 00-5-5l-2 2",
  activity: "M3 12h4l3-8 4 16 3-8h4",
};

const Icon = ({ name }: { name: keyof typeof ICONS }) => (
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={ICONS[name]} /></svg>
);

export default function Sidebar() {
  const path = usePathname();
  const { data: tasks } = usePoll<Task[]>("/tasks?status=open");
  const { data: biz } = usePoll<Businesses>("/businesses", 30000);
  const signOut = async () => { await post("/logout", {}).catch(() => {}); window.location.href = "/login"; };
  const item = (href: string, icon: keyof typeof ICONS, label: string) => (
    <Link key={href} href={href} className={path === href ? "active" : ""} aria-current={path === href ? "page" : undefined}>
      <Icon name={icon} />{label}
    </Link>
  );
  return (
    <aside className="sidebar">
      <div className="brand"><span className="logo">S</span>Side-Business Agent</div>
      <nav>
        {item("/", "overview", "Overview")}
        <div className="side-label">Businesses</div>
        {Object.entries(biz ?? {}).map(([id, b]) => {
          const count = tasks?.filter((t) => t.business === id).length ?? 0;
          const here = path === `/${id}`;
          return (
            <Link key={id} href={`/${id}`} className={here ? "active" : ""} aria-current={here ? "page" : undefined}>
              <i className="dot" style={{ background: COLORS[id] }} aria-hidden />{b.name}
              {count > 0 && <span className="count" title={`${count} open to-dos`}>{count}</span>}
            </Link>
          );
        })}
        <div className="side-label">Settings</div>
        {item("/connections", "connections", "Connections")}
        {item("/activity", "activity", "Activity")}
        {ONLINE && <button className="sign-out" onClick={signOut}>Sign out</button>}
      </nav>
      <p className="side-note">Analytics update daily and to-dos weekly {!ONLINE && " while the backend is on"}. Content is only made when you press a button.</p>
    </aside>
  );
}
