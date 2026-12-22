"use client";
import { useCallback, useEffect, useState } from "react";
import { get } from "./api";

/** Load a path now and again every `ms`, so automatic results appear without a refresh. */
export function usePoll<T>(path: string, ms = 10000) {
  const [data, setData] = useState<T | null>(null);
  const [failed, setFailed] = useState(false);
  const reload = useCallback(
    () => get<T>(path).then((d) => { setData(d); setFailed(false); return true; }).catch(() => { setFailed(true); return false; }),
    [path],
  );
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      const ok = await reload();
      if (!stopped) timer = setTimeout(tick, ok ? ms : 2000); // try again soon if the backend is still starting
    };
    tick();
    return () => { stopped = true; clearTimeout(timer); };
  }, [reload, ms]);
  return { data, failed, reload };
}
