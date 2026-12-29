"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "motion/react";

import { Mascot } from "@/components/common/Mascot";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { UI_TRANSITION } from "@/lib/motion";
import { cn } from "@/lib/utils";

const LINK_CLASS =
  "relative rounded-md py-1 transition-colors duration-200 hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none";

// The quiet top bar shared by the dashboard and the knowledge base: logo, two links, theme switch.
export function SiteHeader() {
  const pathname = usePathname();
  const isKnowledgeBase = pathname.startsWith("/knowledge-base");

  return (
    <header className="flex h-10 items-center justify-between">
      <Link
        href="/"
        className="flex items-center gap-2 rounded-md focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <Mascot className="size-7" />
        <span className="text-[17px] font-medium tracking-[-0.01em]">TenderNest</span>
      </Link>
      <nav className="flex items-center gap-5 text-sm">
        <Link
          href="/"
          className={cn(LINK_CLASS, !isKnowledgeBase ? "font-medium text-foreground" : "text-muted-foreground")}
        >
          RFPs
          {!isKnowledgeBase ? (
            <motion.span
              layoutId="site-nav-indicator"
              aria-hidden
              transition={UI_TRANSITION}
              className="absolute inset-x-0 -bottom-0.5 h-[1.5px] rounded-full bg-foreground"
            />
          ) : null}
        </Link>
        <Link
          href="/knowledge-base"
          className={cn(LINK_CLASS, isKnowledgeBase ? "font-medium text-foreground" : "text-muted-foreground")}
        >
          Knowledge base
          {isKnowledgeBase ? (
            <motion.span
              layoutId="site-nav-indicator"
              aria-hidden
              transition={UI_TRANSITION}
              className="absolute inset-x-0 -bottom-0.5 h-[1.5px] rounded-full bg-foreground"
            />
          ) : null}
        </Link>
        <ThemeToggle />
      </nav>
    </header>
  );
}
