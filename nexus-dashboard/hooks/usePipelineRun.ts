"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { getRun } from "@/lib/api";
import type { PipelineRunDetail } from "@/lib/types";

interface UsePipelineRunReturn {
    run: PipelineRunDetail | null;
    isLoading: boolean;
    error: string | null;
    refetch: () => Promise<void>;
}

export function usePipelineRun(runId: string, pollInterval = 5000): UsePipelineRunReturn {
    const [run, setRun] = useState<PipelineRunDetail | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

    const fetchRun = useCallback(async () => {
        try {
            const data = await getRun(runId);
            setRun(data);
            setError(null);

            // Stop polling once the run is terminal
            if (data.status === "COMPLETED" || data.status === "FAILED" || data.status === "CANCELLED") {
                if (intervalRef.current) {
                    clearInterval(intervalRef.current);
                    intervalRef.current = null;
                }
            }
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to fetch run");
        } finally {
            setIsLoading(false);
        }
    }, [runId]);

    useEffect(() => {
        setIsLoading(true);
        setError(null);
        fetchRun();

        intervalRef.current = setInterval(fetchRun, pollInterval);
        return () => {
            if (intervalRef.current) clearInterval(intervalRef.current);
        };
    }, [fetchRun, pollInterval]);

    return { run, isLoading, error, refetch: fetchRun };
}
