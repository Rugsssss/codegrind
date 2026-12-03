import { motion } from 'motion/react'
import { Link, useLocation } from 'react-router-dom'
import { useEffect, useState } from "react";
import { api } from '../api';
import NotificationDropdown from './notifications/NotificationDropDown';
import { useNotifications } from '@/hooks/useNotifications';
import { useFriendRequests } from '@/hooks/useFriendRequests';
import { useBadgeToasts } from '@/hooks/useBadgeToasts';
import { useGroupInvites } from '@/hooks/useGroupInvites';
import NotificationBell from './notifications/NotificationBell';
import XpChip from './XpChip';

const LINKS = [
  { label: 'Home', to: '/dashboard' },
  { label: 'Questions', to: '/questions' },
  { label: 'Progress', to: '/results' },
]

export default function Navbar() {
  const { pathname } = useLocation()
  const [showNotifications, setShowNotifications] = useState(false);
  const [isModerator, setIsModerator] = useState(false);

  useEffect(() => {
    api<{ is_moderator: boolean }>('/moderation/me/')
      .then((result) => setIsModerator(result.is_moderator))
      .catch(() => setIsModerator(false));
  }, []);
  
  const {
      notifications,
      markAsRead,
      unreadCount,
      error: notificationsError,
      loaded: notificationsLoaded,
    } = useNotifications();

    // One navbar per page, so badge toasts fire exactly once.
    useBadgeToasts(notifications, notificationsLoaded);

    const {
      incomingRequests,
      acceptRequest,
      rejectRequest,
      error: requestsError,
    } = useFriendRequests();

    const {
      invites: groupInvites,
      acceptInvite,
      declineInvite,
      error: invitesError,
    } = useGroupInvites();

    
  return (
    <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3 border-b border-[#1c1c1f] bg-black px-4 py-3 sm:px-8 sm:py-4">
      <span className="shrink-0 text-xl font-extrabold tracking-tight text-[#9bec00]">grind//</span>

      <nav className="order-last flex w-full justify-between gap-4 text-sm sm:justify-center md:order-none md:w-auto md:gap-8">
        {[...LINKS, ...(pathname.startsWith('/submissions') ? [{ label: 'Submission', to: pathname }] : [])].map((link) => {
          const active =
            pathname.startsWith(link.to) || (link.to === '/questions' && pathname.startsWith('/coding'))
          return (
            <Link key={link.to} to={link.to} className="relative pb-1">
              <span className={active ? 'font-semibold text-white' : 'text-[#71717a] transition hover:text-white'}>
                {link.label}
              </span>
              {active && (
                <motion.span
                  layoutId="nav-underline"
                  className="absolute inset-x-0 -bottom-1 h-0.5 rounded-full bg-[#9bec00]"
                  transition={{ type: 'spring', stiffness: 500, damping: 35 }}
                />
              )}
            </Link>
          )
        })}
        {isModerator && (
          <Link to="/moderator" className={pathname.startsWith('/moderator') ? 'font-semibold text-[#9bec00]' : 'text-[#a1a1aa] hover:text-white'}>
            Moderator
          </Link>
        )}
      </nav>

      <div className="flex items-center gap-3">
        <XpChip />
        <div className="relative">
          <NotificationBell
            unreadCount={unreadCount + incomingRequests.length + groupInvites.length}
            onClick={() =>
              setShowNotifications(
                !showNotifications
              )
            }
          />
          <NotificationDropdown
            showNotifications={showNotifications}
            notifications={notifications}
            incomingRequests={incomingRequests}
            acceptRequest={acceptRequest}
            rejectRequest={rejectRequest}
            markAsRead={markAsRead}
            groupInvites={groupInvites}
            acceptInvite={acceptInvite}
            declineInvite={declineInvite}
            error={invitesError ?? requestsError ?? notificationsError}
          />
        </div>

        <Link to="/profile">
          <motion.button
            whileHover={{ scale: 1.04 }}
            whileTap={{ scale: 0.96 }}
            className="rounded-full bg-[#1c1c1f] px-5 py-2 text-sm font-medium text-white hover:bg-[#27272a]"
          >
            Profile
          </motion.button>
        </Link>
      </div>

      </header>
  )
}
