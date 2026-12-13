import type { BannerKind } from './types';

export type StatusBannerProps = { kind: BannerKind; message: string };

export function StatusBanner({ kind, message }: StatusBannerProps) {
  return (
    <div className={`mg-banner mg-banner-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <strong>{kind === 'error' ? 'Something went wrong' : 'Earlier context was lost'}</strong>
      <p dir="auto">{message}</p>
    </div>
  );
}
