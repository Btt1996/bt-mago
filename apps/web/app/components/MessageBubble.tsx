import type { ReactNode } from 'react';
import type { MessageRole } from './types';

export type MessageBubbleProps = { role: MessageRole; children: ReactNode; streaming?: boolean; actions?: ReactNode };

export function MessageBubble({ role, children, streaming = false, actions }: MessageBubbleProps) {
  return (
    <article className={`mg-message mg-${role}`} aria-label={role === 'user' ? 'Your message' : 'BT MAGO reply'} aria-busy={streaming || undefined}>
      {/* Assistant direction lives on its top-level Markdown blocks (dir="auto"
          each), not on this container, so mixed-language replies align per block. */}
      <div className={`mg-content${streaming ? ' mg-streaming' : ''}`} dir={role === 'user' ? 'auto' : undefined}>{children}</div>
      {actions}
    </article>
  );
}
