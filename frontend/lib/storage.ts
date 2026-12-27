"use client";
import { useEffect, useSyncExternalStore } from "react";

function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  return () => window.removeEventListener("storage", callback);
}
export function useStoredValue(key: string, fallback: string) {
  const previousKey = key.replace("job-", "kar-");
  const value = useSyncExternalStore(
    subscribe,
    () => {
      try {
        return (
          localStorage.getItem(key) ??
          localStorage.getItem(previousKey) ??
          fallback
        );
      } catch {
        return fallback;
      }
    },
    () => fallback,
  );
  // Migrate preferences and saved job IDs from the previous brand suffix.
  useEffect(() => {
    if (previousKey === key) return;
    try {
      const previous = localStorage.getItem(previousKey);
      if (previous === null) return;
      if (localStorage.getItem(key) === null)
        localStorage.setItem(key, previous);
      localStorage.removeItem(previousKey);
      window.dispatchEvent(new Event("storage"));
    } catch {
      /* Storage may be disabled. */
    }
  }, [key, previousKey]);
  const set = (next: string) => {
    try {
      localStorage.setItem(key, next);
      window.dispatchEvent(new Event("storage"));
    } catch {
      /* Storage may be disabled. */
    }
  };
  return [value, set] as const;
}
