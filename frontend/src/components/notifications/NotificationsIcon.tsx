import type { PxlKitData } from "@pxlkit/core";
import { Flag, Fire, Heart, LevelUp, Star, Trophy } from "@pxlkit/gamification";
import { Check, Close } from "@pxlkit/ui";
import GameIcon, { type GameColor } from "@/components/GameIcon";

// Where clicking a notification takes you. Friend/group actions live in FriendsAndGroup on /profile.
export function notificationLink(type: string) {
  return ["LEVEL_UP", "STREAK_MILESTONE", "QUESTION_SOLVED"].includes(type)
    ? "/results"
    : "/profile";
}

// Pixel icon + palette colour per notification type. Only icons whose
// silhouette still reads in a single colour at 16-20px are used.
const ICONS: Record<string, [PxlKitData, GameColor]> = {
  QUESTION_SOLVED: [Check, "lime"],
  LEVEL_UP: [LevelUp, "gold"],
  STREAK_MILESTONE: [Fire, "gold"],
  FRIEND_REQUEST: [Heart, "white"],
  FRIEND_ACCEPTED: [Heart, "lime"],
  FRIEND_REJECTED: [Close, "red"],
  GROUP_INVITE: [Flag, "white"],
  GROUP_INVITE_ACCEPTED: [Flag, "lime"],
  GROUP_INVITE_REJECTED: [Flag, "red"],
  GROUP_GOAL_CREATED: [Star, "blue"],
  GROUP_GOAL_COMPLETED: [Trophy, "gold"],
  BADGE_EARNED: [Star, "gold"],
};

export function NotificationIcon({
  type,
  size = 20,
}: {
  type: string;
  size?: number;
}) {
  const entry = ICONS[type];
  if (!entry) return null;
  return <GameIcon icon={entry[0]} color={entry[1]} size={size} />;
}
