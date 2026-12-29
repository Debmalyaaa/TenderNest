import { Suspense } from "react";

import { Workspace } from "@/components/workspace/Workspace";
import { Skeleton } from "@/components/ui/skeleton";

// The id is only known when the page is requested, so it is read inside Suspense.
async function WorkspaceForRfp({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Workspace rfpId={Number(id)} />;
}

export default function RfpWorkspacePage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<Skeleton className="m-4 h-96" />}>
      <WorkspaceForRfp params={params} />
    </Suspense>
  );
}
