export type BrandMarkProps = { variant?: 'compact' | 'full' };

/** Board v2 Tanit-M geometry, matching the project site SVG: gold disc,
 * horizontal bar with its downward point, and bold M. No star or arch. */
export function BrandMark({ variant = 'full' }: BrandMarkProps) {
  return (
    <span className={`mg-brand mg-brand-${variant}`}>
      <svg viewBox="0 0 200 220" aria-hidden="true" focusable="false">
        <circle cx="100" cy="28" r="15" />
        <rect x="46" y="58" width="108" height="13" rx="1.5" />
        <path d="M86 71 L114 71 L100 118 Z" />
        <path d="M48 96 L22 204 L68 204 L86 96 Z M114 96 L132 204 L178 204 L152 96 Z M86 96 L114 96 L100 196 Z" />
      </svg>
      <span className="mg-wordmark">
        <span><strong>MAGO</strong> <small>GPT</small></span>
        {variant === 'full' && <em>Intelligence born in Carthage</em>}
      </span>
    </span>
  );
}
