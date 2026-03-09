import type { Metadata } from 'next'
import './globals.css'
import { Sidebar } from '@/components/layout/Sidebar'
import { TopBar } from '@/components/layout/TopBar'
import { StatusBar } from '@/components/layout/StatusBar'

export const metadata: Metadata = {
  title: 'NEXUS — AI Orchestration Platform',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#07070E] text-[#EEF2FF] antialiased">
        <div className="flex min-h-screen">
          <Sidebar />
          <div className="ml-[220px] flex min-h-screen flex-1 flex-col">
            <TopBar />
            <main className="flex-1 pb-8">{children}</main>
            <StatusBar />
          </div>
        </div>
      </body>
    </html>
  )
}
