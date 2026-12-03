import type { PxlKitData } from '@pxlkit/core'
import {
  Arrow,
  Axe,
  Boots,
  Bow,
  Crown,
  Fire,
  Flag,
  Gem,
  Heart,
  Key,
  LevelUp,
  Lightning,
  MagicWand,
  QuestCompass,
  Ring,
  Shield,
  Star,
  Sword,
  Trophy,
} from '@pxlkit/gamification'
import { Edit, Lock } from '@pxlkit/ui'
import GameIcon, { type GameColor } from './GameIcon'

// Backend badge definitions name their icon (progress/badges.py).
const BADGE_ICONS: Record<string, PxlKitData> = {
  Arrow,
  Axe,
  Boots,
  Bow,
  Crown,
  Edit,
  Fire,
  Flag,
  Gem,
  Heart,
  Key,
  LevelUp,
  Lightning,
  Lock,
  MagicWand,
  QuestCompass,
  Ring,
  Shield,
  Star,
  Sword,
  Trophy,
}

export default function BadgeIcon({
  icon,
  earned = true,
  size = 24,
}: {
  icon: string
  earned?: boolean
  size?: number
}) {
  const color: GameColor = earned ? 'gold' : 'muted'
  return <GameIcon icon={BADGE_ICONS[icon] ?? Star} color={color} size={size} />
}
