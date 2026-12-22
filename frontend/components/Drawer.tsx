"use client";
import { useEffect, useRef } from "react";

export default function Drawer({ title, onClose, children }: { title: React.ReactNode; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} className="drawer" onClose={onClose} onClick={(e) => e.target === ref.current && ref.current?.close()}>
      <div className="drawer-in">
        <div className="row between"><h2>{title}</h2><button onClick={() => ref.current?.close()} aria-label="Close">✕</button></div>
        {children}
      </div>
    </dialog>
  );
}
