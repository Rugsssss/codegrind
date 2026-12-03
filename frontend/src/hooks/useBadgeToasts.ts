import { useToast } from '@pxlkit/ui-kit'
import { createElement, useEffect } from 'react'
import { NotificationIcon } from '@/components/notifications/NotificationsIcon'
import type { Notification } from '@/types/social'

const SEEN_KEY = 'grind.seenBadgeNotifications'
let memorySeen: Set<number> | null = null // fallback when sessionStorage is unavailable

function loadSeen(): Set<number> | null {
  try {
    const raw = sessionStorage.getItem(SEEN_KEY)
    return raw === null ? null : new Set(JSON.parse(raw) as number[])
  } catch {
    return memorySeen
  }
}

function saveSeen(seen: Set<number>) {
  memorySeen = seen
  try {
    sessionStorage.setItem(SEEN_KEY, JSON.stringify([...seen]))
  } catch {
    // private mode etc.: the in-memory copy still prevents repeats this page.
  }
}

/** Toasts newly earned badges, however they were earned (a submission, setting
 *  a goal, joining a group, a friend accepting...). Every unlock creates a
 *  BADGE_EARNED notification, so this watches the notification list. Badges
 *  that already existed when the app was opened are never toasted. */
export function useBadgeToasts(notifications: Notification[], loaded: boolean) {
  const { toast } = useToast()

  useEffect(() => {
    if (!loaded) return
    const badges = notifications.filter((n) => n.notification_type === 'BADGE_EARNED')
    const seen = loadSeen()

    if (seen === null) {
      // First load this session: remember what's already there, toast nothing.
      saveSeen(new Set(badges.map((n) => n.id)))
      return
    }

    const fresh = badges.filter((n) => !seen.has(n.id))
    if (fresh.length === 0) return
    fresh.forEach((n) => seen.add(n.id))
    saveSeen(seen)

    // Message is "Name: description" (progress/badges.py).
    const names = fresh.map((n) => n.message.split(':')[0])
    toast.success({
      title: names.length === 1 ? `Badge unlocked: ${names[0]}` : `${names.length} badges unlocked`,
      message: names.length === 1 ? fresh[0].message.split(': ').slice(1).join(': ') : names.join(' · '),
      icon: createElement(NotificationIcon, { type: 'BADGE_EARNED', size: 18 }),
    })
  }, [notifications, loaded, toast])
}
