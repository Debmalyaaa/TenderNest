import { Check, ChevronRight } from "lucide-react";

import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";

// The steps the assistant took for a reply, folded into one quiet line ("2 steps") that opens on click.
export function StepsSummary({ steps }: { steps: string[] }) {
  const label = steps.length === 1 ? "1 step" : `${steps.length} steps`;
  return (
    <Collapsible className="pb-2">
      <CollapsibleTrigger className="group -ml-1 inline-flex min-h-7 items-center gap-1 rounded-md px-1 text-xs font-medium text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50">
        <ChevronRight className="size-3.5 transition-transform duration-200 group-data-panel-open:rotate-90" />
        {label}
      </CollapsibleTrigger>
      <CollapsibleContent>
        <ul className="mt-1 space-y-1 border-l pl-3 text-xs text-muted-foreground">
          {steps.map((step, index) => (
            <li key={index} className="flex items-center gap-1.5">
              <Check className="size-3 text-emerald-600 dark:text-emerald-400" />
              {step}
            </li>
          ))}
        </ul>
      </CollapsibleContent>
    </Collapsible>
  );
}
