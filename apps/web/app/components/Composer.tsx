'use client';
import { useEffect, useRef, type KeyboardEvent, type MutableRefObject } from 'react';

export type ComposerProps = {
  value: string; busy: boolean; onValueChange: (value: string) => void; onSubmit: () => void;
  onKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  textareaRef?: MutableRefObject<HTMLTextAreaElement | null>;
};

export function Composer({ value, busy, onValueChange, onSubmit, onKeyDown, textareaRef }: ComposerProps) {
  const local = useRef<HTMLTextAreaElement | null>(null);
  useEffect(() => { // visual only: grow with content; CSS max-height caps it
    const el = local.current;
    if (!el) return;
    const fit = () => { el.style.height = 'auto'; el.style.height = `${el.scrollHeight + 2}px`; };
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, [value]);
  return (
    <div className="mg-composer">
      <textarea ref={el => { local.current = el; if (textareaRef) textareaRef.current = el; }} rows={1} dir="auto" value={value}
        aria-label="Message" placeholder="Ahla… اكتب هنا" onChange={e => onValueChange(e.target.value)} onKeyDown={onKeyDown} />
      <button type="button" className="mg-send" onClick={onSubmit} disabled={busy} aria-label={busy ? 'Send (waiting for reply)' : 'Send'}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6" /></svg>
      </button>
    </div>
  );
}
