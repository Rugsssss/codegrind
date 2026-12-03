import { useCallback, useEffect, useState } from "react";
import { api, DATA_CHANGED_EVENT } from "@/api";
import type { Notification } from "@/types/social";

const POLL_MS = 30000;

export function useNotifications() {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const load = useCallback(() => {
    api<Notification[]>("/social/notifications/")
      .then((data) => {
        setNotifications(data);
        setError(null);
        setLoaded(true);
      })
      .catch(() => setError("Couldn't load notifications. Retrying shortly."));
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, POLL_MS);

    // Refresh shortly after any change the user makes (debounced, since one
    // action can send several requests).
    let pending: ReturnType<typeof setTimeout> | undefined;
    const onChange = () => {
      clearTimeout(pending);
      pending = setTimeout(load, 300);
    };
    window.addEventListener(DATA_CHANGED_EVENT, onChange);

    return () => {
      clearInterval(interval);
      clearTimeout(pending);
      window.removeEventListener(DATA_CHANGED_EVENT, onChange);
    };
  }, [load]);

  async function markAllRead() {
    try {
      await api("/social/notifications/read-all/", { method: "POST" });
      setNotifications((previous) => previous.map((n) => ({ ...n, is_read: true })));
      setError(null);
      return true;
    } catch {
      setError("Couldn't mark notifications as read. Please try again.");
      return false;
    }
  }

  async function markAsRead(id: number) {
    try {
      await api(`/social/notifications/${id}/read/`, { method: "POST" });
      setNotifications((previous) =>
        previous.map((n) => (n.id === id ? { ...n, is_read: true } : n)),
      );
    } catch {
      setError("Couldn't mark that notification as read.");
    }
  }

  return {
    notifications,
    markAllRead,
    markAsRead,
    unreadCount,
    error,
    loaded,
  };
}
