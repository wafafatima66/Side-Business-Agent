"use client";
import { useState } from "react";
import RunDrawer from "@/components/RunDrawer";
import { copyText } from "@/components/ui";
import { Businesses, CLAUDE_CHAT, CREATE, ONLINE, Run, VIDEO_REQUEST, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

/** Everything you can make for one business. Nothing is made until a button is pressed. */
export default function CreateButtons({ id, businesses, onClose }: { id: string; businesses: Businesses; onClose?: () => void }) {
  const { data: runs, reload } = usePoll<Run[]>("/runs?limit=50", 4000);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [asked, setAsked] = useState<"" | "copied" | "not copied">("");
  const agents = businesses[id].agents;
  const running = (agent: string) => runs?.find((r) => r.business === id && r.agent === agent && r.status === "running");

  // Claude makes the videos: copy the request, then open the chat to paste it in
  const askClaude = async () => {
    setAsked((await copyText(VIDEO_REQUEST)) ? "copied" : "not copied");
    window.location.href = CLAUDE_CHAT;
  };
  const create = async (agent: string) => {
    if (agent === "video") return askClaude();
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
      {agents.map((a) => (
        <button key={a} className="primary wide" disabled={!CREATE[a]?.ready} onClick={() => create(a)}>
          {running(a) ? <><span className="spinner" aria-hidden /> Working… view</> : <>{CREATE[a]?.label ?? a}{!CREATE[a]?.ready && (ONLINE ? " · on your computer" : " · coming soon")}</>}
        </button>
      ))}
      {agents.includes("video") && CLAUDE_CHAT && (asked
        ? <div className="ask" role="status"><b>{asked === "copied" ? "Request copied. Paste it in the Claude chat and press Enter." : "Copy this into the Claude chat and press Enter:"}</b><p>{VIDEO_REQUEST}</p><a href={CLAUDE_CHAT}>Open the chat again</a></div>
        : <p className="muted">Opens your Claude chat</p>)}
      {error && <p className="notice bad" role="alert">{error}</p>}
      {open !== null && <RunDrawer key={open} id={open} businesses={businesses} onClose={() => { setOpen(null); onClose?.(); }} />}
    </>
  );
}
