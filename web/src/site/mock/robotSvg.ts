import { EYE_CENTERS, HEAD, MOUTH, ROBOT_COLORS, ROBOT_VIEWBOX, SOLID } from '../../components/robot/geometry'

/**
 * O avatar da IA nas conversas das réplicas, parado: o robô na variante cheia (a de menos de 64 px), desenhado com os
 * mesmos números de `geometry.ts` que o `RobotFace` usa. É a versão leve do olho do app (o `MiraOrb` traz o rosto
 * inteiro com todos os estados, que só valem quando ele se mexe): uma imagem `data:` decorativa, um nó só, sem ids. Nos
 * estados que se mexem (pensando, agindo), as cenas usam o `MiraOrb` de verdade.
 *
 * A cabeça é um retângulo arredondado no lugar da superelipse: em 28 px, os dois são o mesmo desenho.
 */
export function robotAvatarSvg(): string {
  const [blue, teal, green] = ROBOT_COLORS.logo
  const smile = MOUTH.smile
  const pupil = (eye: { x: number; y: number }) => ({ x: eye.x + SOLID.pupilRest.x, y: eye.y + SOLID.pupilRest.y })
  const eyes = [pupil(EYE_CENTERS.left), pupil(EYE_CENTERS.right)]
  const round = (n: number) => Math.round(n * 100) / 100
  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${ROBOT_VIEWBOX}">`,
    `<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${blue}"/><stop offset=".5" stop-color="${teal}"/><stop offset="1" stop-color="${green}"/></linearGradient></defs>`,
    `<g fill="${SOLID.earColor}">${SOLID.ears.map((e) => `<rect x="${e.x}" y="${e.y}" width="${e.width}" height="${e.height}" rx="${e.r}"/>`).join('')}</g>`,
    `<path d="M${SOLID.stem.from.x} ${SOLID.stem.from.y}V${SOLID.stem.to.y}" stroke="${ROBOT_COLORS.ink}" stroke-width="${SOLID.stem.width}" stroke-linecap="round"/>`,
    `<circle cx="${SOLID.tip.x}" cy="${SOLID.tip.y}" r="${SOLID.tip.r}" fill="${ROBOT_COLORS.accent}"/>`,
    `<rect x="${HEAD.cx - HEAD.rx}" y="${HEAD.cy - HEAD.ry}" width="${HEAD.rx * 2}" height="${HEAD.ry * 2}" rx="${HEAD.ry * 0.75}" fill="url(#g)"/>`,
    `<g fill="none" stroke="${ROBOT_COLORS.white}" stroke-width="${SOLID.eyeRingWidth}"><circle cx="${EYE_CENTERS.left.x}" cy="${EYE_CENTERS.left.y}" r="${SOLID.eyeRingR}"/><circle cx="${EYE_CENTERS.right.x}" cy="${EYE_CENTERS.right.y}" r="${SOLID.eyeRingR}"/></g>`,
    `<g fill="${ROBOT_COLORS.white}">${eyes.map((p) => `<circle cx="${round(p.x)}" cy="${round(p.y)}" r="${SOLID.pupilR}"/>`).join('')}</g>`,
    `<g fill="${ROBOT_COLORS.glint}">${eyes.map((p) => `<circle cx="${round(p.x + SOLID.glintOffset.x)}" cy="${round(p.y + SOLID.glintOffset.y)}" r="${SOLID.glintR}"/>`).join('')}</g>`,
    `<path d="M${smile.from.x} ${smile.from.y}Q${smile.control.x} ${smile.control.y} ${smile.to.x} ${smile.to.y}" fill="none" stroke="${ROBOT_COLORS.white}" stroke-width="${SOLID.mouthWidth}" stroke-linecap="round"/>`,
    '</svg>',
  ].join('')
}
