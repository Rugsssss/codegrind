import { motion } from "framer-motion";
import { Bell } from "lucide-react";

interface NotificationBellProps {
  unreadCount: number;
  onClick: () => void;
}

export default function NotificationBell({
    unreadCount,
    onClick,
    }: NotificationBellProps) {

    return (
        <motion.button
      onClick={onClick}
      className="relative rounded-full bg-[#1c1c1f] p-2 text-white hover:bg-[#27272a]"
    >
      <Bell size={20} />

      {unreadCount > 0 && (
        <span className="absolute -right-1 -top-1 flex h-5 w-5 items-center justify-center rounded-full bg-[#9bec00] text-xs font-bold text-black">
          {unreadCount}
        </span>
      )}
    </motion.button>
    )

}