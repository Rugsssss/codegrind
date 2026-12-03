export interface Notification {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  is_read: boolean;
  created_at: string;
}

export interface FriendRequest {
  id: number
  sender_username: string
  receiver_username: string
}