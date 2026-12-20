import type { Metadata, Viewport } from 'next';
import './globals.css';
import 'highlight.js/styles/github-dark.css';

export const metadata: Metadata = {
  title: 'BT MAGO — Intelligence born in Carthage',
  description: "BT MAGO — Morphology-Aware, Attestation-Gated Generative Orchestrator. Tunisia's multilingual AI assistant: Derja, Arabic, French, English.",
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#101014',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
