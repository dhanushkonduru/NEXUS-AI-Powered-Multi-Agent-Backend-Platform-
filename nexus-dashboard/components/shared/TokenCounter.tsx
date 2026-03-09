"use client";

import { useEffect, useRef, useState } from "react";
import { formatTokens } from "@/lib/utils";

interface TokenCounterProps {
    value: number;
    label?: string;
    animate?: boolean;
    className?: string;
}

export function TokenCounter({ value, label, animate = true, className }: TokenCounterProps) {
    const [display, setDisplay] = useState(animate ? 0 : value);
    const rafRef = useRef<number>(0);

    useEffect(() => {
        if (!animate) {
            setDisplay(value);
            return;
        }

        const start = performance.now();
        const duration = 800;
        const startVal = 0;

        function tick(now: number) {
            const elapsed = now - start;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
            setDisplay(Math.round(startVal + (value - startVal) * eased));
            if (progress < 1) {
                rafRef.current = requestAnimationFrame(tick);
            }
        }

        rafRef.current = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(rafRef.current);
    }, [value, animate]);

    return (
        <span className={className}>
            <span className="mono-data font-semibold">{formatTokens(display)}</span>
            {label && <span className="ml-1 text-xs text-[var(--text-muted)]">{label}</span>}
        </span>
    );
}
