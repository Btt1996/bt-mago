export type BrandMarkProps = { variant?: 'compact' | 'full' };

/** BT MAGO crimson v2 logo (Ahmed-approved 2026-12-20), same mark as
 * bt-design / bt-mago.pages.dev. Wordmark and tagline unchanged. */
export function BrandMark({ variant = 'full' }: BrandMarkProps) {
  return (
    <span className={`mg-brand mg-brand-${variant}`}>
      {/* Crimson v2 logo: ivory BT shape, burgundy Tanit-M cut, deep burgundy liquid. */}
      <img src="/bt-mago-v2-crimson.svg" alt="" aria-hidden="true" />
      <span className="mg-wordmark">
        <span><strong>BT MAGO</strong></span>
        {variant === 'full' && <em>Intelligence born in Carthage</em>}
      </span>
    </span>
  );
}
