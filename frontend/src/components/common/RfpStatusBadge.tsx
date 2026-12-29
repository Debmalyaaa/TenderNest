import { Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { getRfpStatusColor, getRfpStatusDotColor, getRfpStatusLabel, isProcessing } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { RfpStatus } from "@/lib/types";

export function RfpStatusBadge({ status }: { status: RfpStatus }) {
  return (
    <Badge className={getRfpStatusColor(status)}>
      {isProcessing(status) ? (
        <Loader2 className="animate-spin" />
      ) : (
        <span aria-hidden className={cn("size-1.5 rounded-full", getRfpStatusDotColor(status))} />
      )}
      {getRfpStatusLabel(status)}
    </Badge>
  );
}
