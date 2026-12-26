import { useCallback, useEffect, useRef, useState } from "react";

/** Load data, poll it, and ignore responses that arrive after the inputs changed. */
export function useApi<T>(load: () => Promise<T>, deps: unknown[] = [], pollMs = 10000) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const generation = useRef(0);
  const latest = useRef(load);
  latest.current = load;

  const reload = useCallback(async () => {
    const current = ++generation.current;
    try {
      const value = await latest.current();
      if (current === generation.current) { setData(value); setError(""); }
    } catch (problem) {
      if (current === generation.current) setError((problem as Error).message);
    } finally {
      if (current === generation.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true); setData(undefined);
    void reload();
    const timer = pollMs ? setInterval(() => void reload(), pollMs) : undefined;
    return () => { generation.current++; clearInterval(timer); };
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  return { data, error, loading, reload };
}
