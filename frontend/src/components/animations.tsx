import { animate, motion, useMotionValue, useTransform } from 'motion/react'
import { useEffect } from 'react'

export const CARD = 'rounded-2xl border border-[#1c1c1f] bg-[#111113] p-6'
export const LABEL = 'text-xs font-bold tracking-wide text-[#a1a1aa] uppercase'

export function CountUp({ to, from = 0, delay = 0 }: { to: number; from?: number; delay?: number }) {
  const value = useMotionValue(from)
  const text = useTransform(value, (v) => Math.round(v).toLocaleString())
  useEffect(() => {
    const controls = animate(value, to, { duration: 1.1, delay, ease: 'easeOut' })
    return () => controls.stop()
  }, [value, to, delay])
  return <motion.span>{text}</motion.span>
}

// Staggered fade-up for each block on the page.
export const rise = (step: number) => ({
  initial: { opacity: 0, y: 16 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.4, delay: step * 0.1, ease: 'easeOut' as const },
})
