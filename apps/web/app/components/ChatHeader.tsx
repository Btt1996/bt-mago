import type { Ref } from 'react';
import { BrandMark } from './BrandMark';
import type { LanguageCode, ProviderState } from './types';

export type ChatHeaderProps = {
  language: LanguageCode; onLanguageChange: (language: LanguageCode) => void;
  providerText: string; providerState: ProviderState;
  navigationOpen: boolean; onOpenNavigation: () => void;
  drawerId?: string; openButtonRef?: Ref<HTMLButtonElement>;
};

export function ChatHeader(p: ChatHeaderProps) {
  return (
    <header className="mg-header">
      <div className="mg-header-row">
        <button type="button" ref={p.openButtonRef} className="mg-btn mg-menu" aria-label="Open conversations" aria-expanded={p.navigationOpen}
          aria-controls={p.navigationOpen ? p.drawerId ?? 'mago-drawer' : undefined} onClick={p.onOpenNavigation}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h10" /></svg>
        </button>
        <span className="mg-header-brand"><BrandMark variant="compact" /></span>
        <select className="mg-select" aria-label="Reply language" value={p.language} onChange={e => p.onLanguageChange(e.target.value as LanguageCode)}>
          <option value="auto">Auto</option><option value="derja">Derja</option><option value="arabic">العربية</option>
          <option value="french">Français</option><option value="english">English</option>
        </select>
      </div>
      <p className={`mg-provider mg-provider-${p.providerState}`}>{p.providerText}</p>
    </header>
  );
}
