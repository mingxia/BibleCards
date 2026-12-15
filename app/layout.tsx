import type { Metadata, Viewport } from 'next';
import './globals.css';
export const metadata: Metadata = {
  title: '卡片圣经 · BibleCards',
  description: '一张卡片，一段经文，一刻陪伴。大字、离线优先的圣经听读应用。',
  applicationName: '卡片圣经',
  icons: { icon: '/icons/icon.svg' },
  manifest: '/manifest.webmanifest',
  appleWebApp: { capable: true, statusBarStyle: 'default', title: '卡片圣经' }
};
export const viewport: Viewport = { width: 'device-width', initialScale: 1, viewportFit: 'cover', themeColor: '#f6f3ee' };
export default function RootLayout({ children }: Readonly<{children: React.ReactNode}>) {
  return <html lang="zh-CN"><body>{children}</body></html>;
}