import { useState } from "react";
import { useToast } from "@pxlkit/ui-kit";
import Navbar from "@/components/Navbar";
import {
  Bell,
} from "lucide-react";
import { useNotifications } from "@/hooks/useNotifications";
import NotificationCard from "@/components/notifications/NotificationCard";

export default function Notifications() {
  const [filter, setFilter] = useState("ALL");
  const { toast } = useToast();

  const {
    notifications,
    markAllRead,
    markAsRead,
    error,
  } = useNotifications();
    
    const filteredNotifications =
        notifications.filter(
            (notification) => {
            if (filter === "ALL") {
                return true;
            }

            if (filter === "UNREAD") {
                return !notification.is_read;
            }

            return (
                notification.notification_type ===
                filter
            );
            }
        );

  return (
    <div
      data-theme="grind"
      className="min-h-screen bg-base-100 text-base-content"
    >
      <Navbar />

      <div className="mx-auto max-w-4xl p-8">
        <div className="flex items-start justify-between">
            <div>
                <h1 className="text-4xl font-bold">
                notifications.
                </h1>

                <p className="mt-2 text-base-content/60">
                Your notification history.
                </p>

                <p className="mt-1 text-sm text-base-content/50">
                {notifications.length} notifications •{" "}
                {
                    notifications.filter(
                    (notification) =>
                        !notification.is_read
                    ).length
                } unread
                </p>
            </div>
        </div>

        <div className="mt-6 flex gap-2">
            <button
                className="btn btn-sm"
                onClick={() => setFilter("ALL")}
            >
                All
            </button>

            <button
                className="btn btn-sm"
                onClick={() => setFilter("UNREAD")}
            >
                Unread
            </button>

            <button
                className="btn btn-sm"
                onClick={() =>
                setFilter("FRIEND_REQUEST")
                }
            >
                Requests
            </button>

            <button
                className="btn btn-sm"
                onClick={() =>
                setFilter("FRIEND_ACCEPTED")
                }
            >
                Accepted
            </button>
            <button
                className="btn btn-sm"
                onClick={async () => {
                  if (await markAllRead()) toast.success("All caught up");
                }}
                >
                Mark All Read
            </button>
        </div>

        {error && (
          <p role="alert" className="mt-6 rounded-xl border border-error/40 bg-error/10 px-4 py-3 text-sm text-error">
            {error}
          </p>
        )}

        <div className="mt-8 space-y-4">
          {filteredNotifications.length === 0 ? (
            <div className="card bg-base-200">
                <div className="card-body items-center text-center">
                    <Bell
                    size={36}
                    className="text-base-content/40"
                    />

                    <p className="text-base-content/60">
                    You're all caught up.
                    </p>
                </div>
            </div>
          ) : (
            filteredNotifications.map((notification) => (
              <NotificationCard
                key={notification.id}
                notification={notification}
                markAsRead={markAsRead}
              />
            ))
          )}
        </div>
      </div>
    </div>
  );
}