"use client";

import { useState, useEffect, useCallback } from "react";
import { api } from "@/lib/api";
import type { KpisResponse } from "@/types";

/**
 * Fetches KPI data from the backend.
 * Auto-refreshes every 60 seconds so the top bar stays current.
 */
export function useKpis(platform = "all") {
  const [data,    setData]    = useState<KpisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState<string | null>(null);

  const fetch_ = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      setData(await api.kpis(platform));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load KPIs");
    } finally {
      setLoading(false);
    }
  }, [platform]);

  useEffect(() => {
    fetch_();
    const id = setInterval(fetch_, 60_000);
    return () => clearInterval(id);
  }, [fetch_]);

  return { data, loading, error, refetch: fetch_ };
}
