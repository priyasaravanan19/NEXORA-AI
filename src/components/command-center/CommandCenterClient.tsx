"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Info, X } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import { CommandCenterHeader } from "./CommandCenterHeader";
import { CommandInputCard } from "./CommandInputCard";
import { ExampleCommandsGrid } from "./ExampleCommandsGrid";
import { CommandPreviewPanels } from "./CommandPreviewPanels";
import { RecentCommandsSection } from "./RecentCommandsSection";
import {
  executionsApi,
  getApiErrorMessage,
  orchestratorApi,
} from "@/lib/apiClient";
import { ExecutionRecord, OrchestratorRunResponse } from "@/lib/types";
import { MAX_COMMAND_LENGTH } from "@/data/commandCenterData";

function CommandCenterContent() {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [placeholderNotice, setPlaceholderNotice] = useState<string | null>(
    null
  );

  const [commandInput, setCommandInput] = useState("");
  const [documentIdInput, setDocumentIdInput] = useState("");
  const [approvalIdInput, setApprovalIdInput] = useState("");

  const [isRunning, setIsRunning] = useState(false);
  const [lastCommandRun, setLastCommandRun] = useState("");
  const [orchestratorResult, setOrchestratorResult] =
    useState<OrchestratorRunResponse | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const [recentExecutions, setRecentExecutions] = useState<ExecutionRecord[]>(
    []
  );
  const [recentLoading, setRecentLoading] = useState(true);
  const [recentUnavailable, setRecentUnavailable] = useState<string | null>(
    null
  );

  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const outputRef = useRef<HTMLDivElement | null>(null);

  const loadRecentExecutions = useCallback(async () => {
    try {
      const res = await executionsApi.list();
      setRecentExecutions(res.executions ?? []);
      setRecentUnavailable(null);
    } catch (err) {
      setRecentUnavailable(
        getApiErrorMessage(err, "Recent execution history unavailable.")
      );
    } finally {
      setRecentLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadRecentExecutions();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadRecentExecutions]);

  const executePipeline = async (
    rawCommand: string,
    overrideApprovalId?: string
  ) => {
    const cleanCmd = rawCommand.trim();
    if (!cleanCmd) {
      setApiError("Enter a valid natural-language command before submitting.");
      return;
    }
    if (cleanCmd.length > MAX_COMMAND_LENGTH) {
      setApiError(
        `Command length cannot exceed ${MAX_COMMAND_LENGTH} characters.`
      );
      return;
    }

    setApiError(null);
    setIsRunning(true);
    setLastCommandRun(cleanCmd);

    try {
      const effectiveApprovalId = (
        overrideApprovalId ?? approvalIdInput
      ).trim();
      const res = await orchestratorApi.run({
        command: cleanCmd,
        document_id: documentIdInput.trim() || undefined,
        approval_id: effectiveApprovalId || undefined,
      });
      setOrchestratorResult(res);
      await loadRecentExecutions();

      requestAnimationFrame(() => {
        outputRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      });
    } catch (err) {
      setApiError(
        getApiErrorMessage(
          err,
          "Orchestrator request failed. Check backend connectivity."
        )
      );
    } finally {
      setIsRunning(false);
    }
  };

  const handleClear = () => {
    setCommandInput("");
    setDocumentIdInput("");
    setApprovalIdInput("");
    setOrchestratorResult(null);
    setLastCommandRun("");
    setApiError(null);
    textareaRef.current?.focus();
  };

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={(label) =>
          setPlaceholderNotice(
            `"${label}" settings remain managed through backend configuration.`
          )
        }
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <CommandCenterHeader
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
        />

        <main className="flex-1 px-5 sm:px-7 py-5">
          <div className="mx-auto w-full max-w-6xl space-y-6">
            {placeholderNotice && (
              <div
                role="status"
                className="flex items-center justify-between gap-3 rounded-xl border border-[#3B82F6]/45 bg-[#142B49] px-4 py-2.5 text-xs text-[#F8FAFC]"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <Info className="w-4 h-4 shrink-0 text-[#60A5FA]" />
                  <span className="truncate">{placeholderNotice}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setPlaceholderNotice(null)}
                  className="shrink-0 text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
                  aria-label="Dismiss notice"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            )}

            {apiError && (
              <div
                role="alert"
                className="flex items-start justify-between gap-3 rounded-xl border border-red-400/40 bg-red-950/35 px-4 py-3 text-xs text-red-200"
              >
                <div className="flex items-start gap-2.5">
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-300 mt-0.5" />
                  <span>{apiError}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setApiError(null)}
                  className="shrink-0 text-red-200 hover:text-white cursor-pointer"
                  aria-label="Dismiss error"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            )}

            <CommandInputCard
              value={commandInput}
              onChange={(next) => {
                setCommandInput(next);
                setApiError(null);
              }}
              documentId={documentIdInput}
              onDocumentIdChange={setDocumentIdInput}
              approvalId={approvalIdInput}
              onApprovalIdChange={setApprovalIdInput}
              onClear={handleClear}
              onSubmit={() => void executePipeline(commandInput)}
              loading={isRunning}
              textareaRef={textareaRef}
            />

            <ExampleCommandsGrid
              activeCommand={commandInput}
              onSelectExample={(cmd) => {
                setCommandInput(cmd);
                setApiError(null);
                textareaRef.current?.focus();
              }}
            />

            {orchestratorResult && (
              <div ref={outputRef}>
                <CommandPreviewPanels
                  commandText={lastCommandRun || commandInput}
                  result={orchestratorResult}
                  loading={isRunning}
                  onResubmitClarified={(clarified) => {
                    setCommandInput(clarified);
                    void executePipeline(clarified);
                  }}
                  onReuseWithApproval={(aprId) => {
                    setApprovalIdInput(aprId);
                    void executePipeline(lastCommandRun || commandInput, aprId);
                  }}
                />
              </div>
            )}

            <RecentCommandsSection
              records={recentExecutions}
              loading={recentLoading}
              unavailableReason={recentUnavailable}
              onLoadCommand={(cmd) => {
                setCommandInput(cmd);
                textareaRef.current?.focus();
              }}
            />
          </div>
        </main>
      </div>
    </div>
  );
}

export function CommandCenterClient() {
  return (
    <AuthGuard>
      <CommandCenterContent />
    </AuthGuard>
  );
}
