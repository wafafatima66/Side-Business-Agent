"use client";
import { useState } from "react";
import RunDrawer from "@/components/RunDrawer";
import { VideoButton } from "@/components/ui";
import { Businesses, CLAUDE_CHAT, CREATE, ONLINE, Run, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** Everything you can make for one business. Nothing is made until a button is pressed. */
export default function CreateButtons({ id, businesses, onClose }: { id: string; businesses: Businesses; onClose?: () => void }) {
  const { data: runs, reload } = usePoll<Run[]>("/runs?limit=50", 4000);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const agents = businesses[id].agents;
  const running = (agent: string) => runs?.find((r) => r.business === id && r.agent === agent && r.status === "running");

  const create = async (agent: string) => {
    const active = running(agent);
    if (active) return setOpen(active.id);
    try {
      setOpen((await post<{ id: number }>("/runs", { business: id, agent })).id);
      setError("");
      reload();
    } catch {
      setError("That didn't start. Is the backend running?");
    }
  };

  return (
    <>
      {agents.map((a) => a === "video" && CLAUDE_CHAT ? <VideoButton key={a} /> : (
        <button key={a} className="primary wide" disabled={!CREATE[a]?.ready} onClick={() => create(a)}>
          {running(a) ? <><span className="spinner" aria-hidden /> Working… view</> : <>{CREATE[a]?.label ?? a}{!CREATE[a]?.ready && (ONLINE ? " · on your computer" : " · coming soon")}</>}
        </button>
      ))}
      {error && <p className="notice bad" role="alert">{error}</p>}
      {open !== null && <RunDrawer key={open} id={open} businesses={businesses} onClose={() => { setOpen(null); onClose?.(); }} />}
    </>
  );
}
