import { BrandMark } from './BrandMark';
import type { ConversationSummary } from './types';

export type ConversationNavProps = {
  conversations: ConversationSummary[]; activeId: string; idPrefix: string;
  onNewConversation: () => void; onSelect: (id: string) => void;
};

export function ConversationNav({ conversations, activeId, idPrefix, onNewConversation, onSelect }: ConversationNavProps) {
  const headingId = `${idPrefix}-history`;
  return (
    <nav className="mg-nav" aria-labelledby={headingId}>
      <BrandMark />
      <button type="button" className="mg-btn mg-btn-outline" onClick={onNewConversation}>
        <span aria-hidden="true">+</span> New conversation
      </button>
      <h2 id={headingId}>Conversations</h2>
      {conversations.length === 0 ? <p className="mg-muted">No conversations yet.</p> : (
        <ul>
          {conversations.map(c => (
            <li key={c.id}>
              <button type="button" id={`${idPrefix}-${c.id}`} aria-current={c.id === activeId ? 'true' : undefined} onClick={() => onSelect(c.id)}>
                <span dir="auto">{c.title}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </nav>
  );
}
