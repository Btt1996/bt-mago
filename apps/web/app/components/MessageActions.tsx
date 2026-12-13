export type MessageActionsProps = {
  onCopy?: () => void; onRegenerate?: () => void; copyDisabled?: boolean; regenerateDisabled?: boolean; copied?: boolean;
};

export function MessageActions({ onCopy, onRegenerate, copyDisabled, regenerateDisabled, copied }: MessageActionsProps) {
  if (!onCopy && !onRegenerate) return null;
  return (
    <div className="mg-actions">
      {onCopy && <button type="button" className="mg-btn" onClick={onCopy} disabled={copyDisabled}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 9h10v11H9zM15 5H5v11" /></svg>{copied ? 'Copied' : 'Copy'}</button>}
      {onRegenerate && <button type="button" className="mg-btn" onClick={onRegenerate} disabled={regenerateDisabled}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12a7 7 0 1 1-2-5M17 3v4h-4" /></svg>Regenerate</button>}
    </div>
  );
}
