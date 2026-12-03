import { timeAgo } from "@/utils/timeAgo";
import { useNavigate } from "react-router-dom";
import {NotificationIcon, notificationLink} from "@/components/notifications/NotificationsIcon";
import type { Notification } from "@/types/social";

interface NotificationCardProps {
  notification: Notification;
  markAsRead: (id: number) => void;
}

export default function NotificationCard({
  notification,
  markAsRead,
}: NotificationCardProps) {
  const navigate = useNavigate();

  return (
    <button
      type="button"
      onClick={() => {
        markAsRead(notification.id);
        navigate(notificationLink(notification.notification_type));
      }}
      className={`card w-full cursor-pointer border text-left hover:brightness-125 ${
        notification.is_read
          ? "border-base-300 bg-base-200"
          : "border-[#9bec00] bg-[#9bec00]/5"
      }`}
    >
      <div className="card-body">
        <div className="flex items-start gap-3">
          <NotificationIcon
            type={notification.notification_type}
          />

          <div className="flex-1">
            {!notification.is_read && (
              <span className="badge badge-primary badge-sm">
                New
              </span>
            )}

            <h2 className="font-bold">
              {notification.title}
            </h2>

            <p>
              {notification.message}
            </p>

            <p className="text-sm text-base-content/50">
              {timeAgo(
                notification.created_at
              )}
            </p>
          </div>
        </div>
      </div>
    </button>
  );
}