import { motion } from 'motion/react'
import type { HTMLMotionProps } from 'motion/react'
import { list, listItem } from '../lib/motion'

/** Contêiner cujos filhos `StaggerItem` entram em cascata (fade + 8px). Troque a `key` para repetir a entrada. */
export function Stagger(props: HTMLMotionProps<'div'>) {
  return <motion.div variants={list} initial="hidden" animate="show" {...props} />
}

export function StaggerItem(props: HTMLMotionProps<'div'>) {
  return <motion.div variants={listItem} {...props} />
}
