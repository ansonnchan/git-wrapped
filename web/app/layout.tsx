import type { Metadata, Viewport } from 'next';
import { Instrument_Sans, Young_Serif } from 'next/font/google';
import type { ReactNode } from 'react';
import { Clearing } from '../components/Clearing';
import { TopBar } from '../components/TopBar';
import './globals.css';

const sans = Instrument_Sans({ subsets: ['latin'], variable: '--sans' });
const serif = Young_Serif({ subsets: ['latin'], weight: '400', variable: '--serif' });

export const metadata: Metadata = {
  title: 'Git Wrapped',
  description: 'Your year in code, wrapped. Enter a GitHub username and get a recap.',
  icons: {
    icon: [
      { url: '/favicon.ico', sizes: 'any' },
      { url: '/icon-192.png', sizes: '192x192' },
    ],
    apple: '/apple-touch-icon.png',
  },
};

export const viewport: Viewport = { themeColor: '#22334a', colorScheme: 'dark' };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${serif.variable}`}>
      <body>
        <Clearing>
          <TopBar />
          {children}
        </Clearing>
      </body>
    </html>
  );
}
