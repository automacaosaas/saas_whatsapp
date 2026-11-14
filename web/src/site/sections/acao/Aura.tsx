/**
 * A aura atrás dos celulares (spec v2, 2.2): um halo luar, uma mancha anil bem leve e duas órbitas pontilhadas em
 * noite que passam por trás dos aparelhos, a 62% da altura do palco. Só decoração (`aria-hidden`), sem cor quente:
 * esta seção não tem luz.
 */
export function Aura() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0">
      <span className="absolute left-1/2 top-1/2 h-[600px] max-h-full w-[760px] max-w-full -translate-x-1/2 -translate-y-1/2 bg-[radial-gradient(closest-side,rgba(246,237,216,.95),rgba(246,237,216,0))]" />
      <span className="absolute left-1/2 top-1/2 h-[420px] w-[420px] max-w-full -translate-y-[calc(50%+60px)] translate-x-[-50%] rounded-full bg-[radial-gradient(closest-side,rgba(27,43,110,.08),rgba(27,43,110,0))] md:translate-x-[calc(-50%+180px)]" />
      <svg
        className="absolute left-1/2 top-[62%] w-[880px] max-w-none -translate-x-1/2 -translate-y-1/2 max-md:w-[560px]"
        viewBox="0 0 880 280"
        fill="none"
        stroke="#0B1530"
        strokeOpacity="0.22"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeDasharray="0 9"
        focusable="false"
      >
        <ellipse cx="440" cy="140" rx="330" ry="96" vectorEffect="non-scaling-stroke" />
        <ellipse cx="440" cy="140" rx="430" ry="132" vectorEffect="non-scaling-stroke" />
      </svg>
    </div>
  )
}
