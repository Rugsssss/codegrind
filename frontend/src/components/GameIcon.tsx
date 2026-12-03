import { PxlKitIcon, type PxlKitData } from '@pxlkit/core'

/** grind// palette for pixel icons. Icons are always drawn in one flat colour
 *  from this list (never PXLKIT's multicolour art) so they sit inside the
 *  existing black/lime look as small accents. */
export const GAME_COLORS = {
  lime: '#9bec00',
  gold: '#facc15',
  red: '#f87171',
  blue: '#60a5fa',
  white: '#f4f4f5',
  silver: '#d4d4d8',
  bronze: '#d97706',
  muted: '#71717a',
} as const

export type GameColor = keyof typeof GAME_COLORS

/** A PXLKIT pixel icon in a single palette colour. Decorative by default
 *  (the text next to it says what it means); pass `label` when it stands alone. */
export default function GameIcon({
  icon,
  color = 'lime',
  size = 16,
  label,
  className,
}: {
  icon: PxlKitData
  color?: GameColor
  size?: number
  label?: string
  className?: string
}) {
  return (
    <PxlKitIcon
      icon={icon}
      size={size}
      appearance="solid"
      color={GAME_COLORS[color]}
      decorative={!label}
      aria-label={label}
      className={className}
    />
  )
}
