import type { ReactNode, Ref } from 'react';

export type AppShellProps = {
  navigation: ReactNode; drawer?: ReactNode; header: ReactNode;
  children: ReactNode; composer: ReactNode; scrollRef?: Ref<HTMLDivElement>;
};

export function AppShell({ navigation, drawer, header, children, composer, scrollRef }: AppShellProps) {
  return (
    <div className="mg-shell">
      <aside className="mg-sidebar" aria-label="Conversations">{navigation}</aside>
      {drawer}
      <main className="mg-main">
        {header}
        <div className="mg-scroll" ref={scrollRef}><div className="mg-column">{children}</div></div>
        <div className="mg-dock"><div className="mg-column">{composer}</div></div>
      </main>
    </div>
  );
}
