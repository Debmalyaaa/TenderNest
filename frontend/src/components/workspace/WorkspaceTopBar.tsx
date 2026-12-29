import Link from "next/link";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";

import { ExportMenu } from "@/components/workspace/ExportMenu";
import { UploadVersionDialog } from "@/components/workspace/UploadVersionDialog";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { RfpDetail } from "@/lib/types";

interface WorkspaceTopBarProps {
  rfp: RfpDetail;
  isSidebarOpen: boolean;
  onToggleSidebar: () => void;
  onGoToQuestion: (questionId: number) => void;
}

// The thin bar above the chat: sidebar button, RFP name, new version upload and export.
export function WorkspaceTopBar({ rfp, isSidebarOpen, onToggleSidebar, onGoToQuestion }: WorkspaceTopBarProps) {
  return (
    <header className="shrink-0">
      <div className="flex h-12 items-center gap-2 border-b px-3 sm:px-4">
        <Tooltip>
          <TooltipTrigger
            render={
              <Button
                variant="ghost"
                size="icon"
                onClick={onToggleSidebar}
                aria-label={isSidebarOpen ? "Hide sidebar" : "Show sidebar"}
                aria-expanded={isSidebarOpen}
                aria-controls="workspace-sidebar"
              />
            }
          >
            {isSidebarOpen ? <PanelLeftClose /> : <PanelLeftOpen />}
          </TooltipTrigger>
          <TooltipContent>Toggle sidebar (⌘B / Ctrl+B)</TooltipContent>
        </Tooltip>

        <p className="min-w-0 flex-1 truncate text-sm">
          <span className="font-medium">{rfp.client_name}</span>
          <span className="font-mono text-xs text-muted-foreground"> · v{rfp.version}</span>
        </p>

        <UploadVersionDialog rfp={rfp} />
        <ExportMenu rfp={rfp} onGoToQuestion={onGoToQuestion} />
      </div>

      {rfp.newer_version_id !== null ? (
        <div className="border-b border-amber-500/20 bg-amber-500/[0.08] px-4 py-2 text-center text-sm text-amber-900 dark:text-amber-200">
          A newer version exists.{" "}
          <Link href={`/rfps/${rfp.newer_version_id}`} className="font-medium underline">
            Open the latest version
          </Link>
        </div>
      ) : null}
    </header>
  );
}
