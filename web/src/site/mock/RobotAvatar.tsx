import { svgDataUri } from '../avatars/svg'
import { robotAvatarSvg } from './robotSvg'

/** O avatar parado da IA nas réplicas (o desenho está em robotSvg.ts): uma imagem decorativa, um nó só. */
const SRC = svgDataUri(robotAvatarSvg())

export function RobotAvatar({ size = 28 }: { size?: number }) {
  return (
    <img
      src={SRC}
      alt=""
      width={size}
      height={size}
      decoding="async"
      data-robot-avatar=""
      className="mt-0.5 block shrink-0"
    />
  )
}
