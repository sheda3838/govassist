"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError } from "@/lib/api";

/**
 * Loads data from the API and re-loads when `deps` change (e.g. the language).
 * Returns { data, error, loading, reload }. Out-of-date responses are ignored.
 */
export function useApi<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    // Start a new load whenever the inputs change.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    load()
      .then((result) => {
        if (current) {
          setData(result);
          setError(null);
        }
      })
      .catch((e) => {
        if (current) setError(e instanceof ApiError ? e : new ApiError(0, "internal_error", String(e)));
      })
      .finally(() => current && setLoading(false));
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  return { data, error, loading, reload, setData };
}
