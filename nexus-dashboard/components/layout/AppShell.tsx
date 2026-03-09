"use client";

import { useState } from "react";
import { Sidebar } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";
import { StatusBar } from "@/components/layout/StatusBar";
import { PageTransition } from "@/components/shared/PageTransition";
import { ErrorBoundary } from "@/components/shared/ErrorBoundary";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
    const [collapsed, setCollapsed] = useState(false);
    const [mobileOpen, setMobileOpen] = useState(false);

    return (
        <div className="flex min-h-screen">
            <Sidebar
                collapsed={collapsed}
                onToggle={() => setCollapsed(!collapsed)}
                mobileOpen={mobileOpen}
                onMobileClose={() => setMobileOpen(false)}
            />
            <div
                className={cn(
                    "flex flex-1 flex-col transition-all duration-300",
                    collapsed ? "lg:pl-16" : "lg:pl-60",
                    "pl-0" // Mobile: no padding, full width
                )}
            >
                <TopBar onMobileMenuToggle={() => setMobileOpen(!mobileOpen)} />
                <main className="flex-1 p-4 pb-12 sm:p-6">
                    <ErrorBoundary>
                        <PageTransition>{children}</PageTransition>
                    </ErrorBoundary>
                </main>
                <StatusBar />
            </div>
        </div>
    );
}
