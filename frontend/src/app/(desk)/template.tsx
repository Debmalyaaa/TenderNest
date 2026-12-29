import { PageTransition } from "@/components/common/PageTransition";

// Re-mounts on navigation between "/" and "/knowledge-base", giving every route change a calm glide.
export default function DeskTemplate({ children }: { children: React.ReactNode }) {
  return <PageTransition>{children}</PageTransition>;
}
