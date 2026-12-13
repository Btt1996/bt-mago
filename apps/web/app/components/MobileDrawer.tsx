import type { ReactNode, Ref } from 'react';

export type MobileDrawerProps = {
  open: boolean; onClose: () => void; children: ReactNode; id?: string;
  panelRef?: Ref<HTMLDivElement>; closeButtonRef?: Ref<HTMLButtonElement>;
};

export function MobileDrawer({ open, onClose, children, id = 'mago-drawer', panelRef, closeButtonRef }: MobileDrawerProps) {
  if (!open) return null;
  return (
    <div className="mg-drawer">
      <button type="button" className="mg-backdrop" tabIndex={-1} aria-label="Close conversations" onClick={onClose} />
      <div id={id} ref={panelRef} className="mg-drawer-panel" role="dialog" aria-modal="true" aria-label="Conversations" tabIndex={-1}>
        <button type="button" ref={closeButtonRef} className="mg-btn mg-close" aria-label="Close menu" onClick={onClose}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
        {children}
      </div>
    </div>
  );
}
