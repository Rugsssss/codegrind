import type { Notification, FriendRequest } from "@/types/social";
import { Link, useNavigate } from "react-router-dom";
import { NotificationIcon, notificationLink } from "@/components/notifications/NotificationsIcon";
import type { GroupInvite } from "@/hooks/useGroupInvites";

interface NotificationDropdownProps {
  showNotifications: boolean;
  notifications: Notification[];
  incomingRequests: FriendRequest[];
  markAsRead: (id: number) => void;
  acceptRequest: (id: number) => void;
  rejectRequest: (id: number) => void;
  groupInvites: GroupInvite[];
  acceptInvite: (id: number) => void;
  declineInvite: (id: number) => void;
  error: string | null;
}

export default function NotificationDropdown({
    showNotifications,
    notifications,
    incomingRequests,
    markAsRead,
    acceptRequest,
    rejectRequest,
    groupInvites,
    acceptInvite,
    declineInvite,
    error,
    }: NotificationDropdownProps) {
    const navigate = useNavigate();

    return (
        <>
            {showNotifications && (
            <div className="absolute right-0 top-12 z-50 w-96 rounded-xl border border-[#2a2a2a] bg-[#111] shadow-xl">
              <div className="border-b border-[#2a2a2a] p-4">
                <h3 className="font-semibold">
                  Notifications
                </h3>
              </div>

              {error && (
                <p role="alert" className="border-b border-[#2a2a2a] bg-[#f87171]/10 px-4 py-2 text-sm text-[#f87171]">
                  {error}
                </p>
              )}

              <div className="max-h-96 overflow-y-auto">
                {groupInvites.length > 0 && (
                  <div className="border-b border-[#222] p-4">
                    <h4 className="mb-3 font-semibold">
                      Group Invites
                    </h4>

                    {groupInvites.map((invite) => (
                      <div
                        key={invite.id}
                        className="mb-3 rounded-lg bg-[#1a1a1a] p-3"
                      >
                        <p className="text-sm">
                          <strong>{invite.invited_by ?? "Someone"}</strong>{" "}
                          invited you to join <strong>{invite.group.name}</strong>
                        </p>
                        <p className="mt-1 text-xs text-zinc-500">
                          {invite.group.members.filter((m) => m.status === "ACTIVE").length} of{" "}
                          {invite.group.max_members} seats filled
                        </p>

                        <div className="mt-3 flex gap-2">
                          <button
                            onClick={() => acceptInvite(invite.id)}
                            className="btn btn-success btn-sm"
                          >
                            Join
                          </button>

                          <button
                            onClick={() => declineInvite(invite.id)}
                            className="btn btn-error btn-sm"
                          >
                            Decline
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {incomingRequests.length > 0 && (
                  <div className="border-b border-[#222] p-4">
                    <h4 className="mb-3 font-semibold">
                      Friend Requests
                    </h4>

                    {incomingRequests.map((request) => (
                      <div
                        key={request.id}
                        className="mb-3 rounded-lg bg-[#1a1a1a] p-3"
                      >
                        <p className="text-sm">
                          <strong>
                            {request.sender_username}
                          </strong>{" "}
                          sent you a friend request
                        </p>

                        <div className="mt-3 flex gap-2">
                          <button
                            onClick={() =>
                              acceptRequest(request.id)
                            }
                            className="btn btn-success btn-sm"
                          >
                            Accept
                          </button>

                          <button
                            onClick={() =>
                              rejectRequest(request.id)
                            }
                            className="btn btn-error btn-sm"
                          >
                            Reject
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {notifications.length === 0 ? (
                  <p className="p-4 text-sm text-zinc-400">
                    No notifications.
                  </p>
                ) : (
                  notifications.map((notification) => (
                    <div
                      key={notification.id}
                      onClick={() => {
                        markAsRead(notification.id);
                        navigate(notificationLink(notification.notification_type));
                      }}
                      className={`cursor-pointer border-b border-[#222] p-4 hover:bg-[#1a1a1a] ${
                        notification.is_read
                          ? "opacity-50"
                          : "bg-[#9bec00]/10"
                      }`}
                    >
                      <div className="flex gap-3">
                        <span className="mt-0.5 shrink-0">
                          <NotificationIcon type={notification.notification_type} size={18} />
                        </span>
                        <div className="min-w-0">
                          <p className="font-semibold">
                            {notification.title}
                          </p>

                          <p className="mt-1 text-sm text-zinc-400">
                            {notification.message}
                          </p>

                          <p className="mt-1 text-xs text-zinc-500">
                            {new Date(
                              notification.created_at
                            ).toLocaleString()}
                          </p>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>

              <div className="p-3 border-t border-[#222]">
                  <Link
                    to="/notifications"
                    className="text-sm font-medium text-[#9bec00] hover:underline"
                  >
                    View All Notifications →
                  </Link>
              </div>
            </div>
          )}
        </>
    )
}