import type { Metadata } from "next";
import { Fragment_Mono } from "next/font/google";
import localFont from "next/font/local";
import "./globals.css";

import { AppProviders } from "@/components/common/AppProviders";
import { DesignDials } from "@/components/common/DesignDials";
import { Toaster } from "@/components/ui/sonner";

// TenderNest's type, both free under the SIL Open Font License (picked from uncut.wtf):
// Overused Grotesk for everything you read, Fragment Mono for question numbers, counts and stamps.
const overusedGrotesk = localFont({
  src: "./fonts/OverusedGrotesk-VF.woff2",
  variable: "--font-overused-grotesk",
  weight: "300 900",
});

const fragmentMono = Fragment_Mono({
  variable: "--font-fragment-mono",
  weight: "400",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "TenderNest",
  description: "RFP answers from your own approved library, with a person signing off every risky one",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // next-themes sets the "dark" class on <html> before React loads, so React must not complain about it.
    <html
      lang="en"
      suppressHydrationWarning
      className={`${overusedGrotesk.variable} ${fragmentMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <AppProviders>
          {children}
          <Toaster richColors position="top-right" />
          {/* Live design controls, only while developing (npm run dev). */}
          {process.env.NODE_ENV === "development" ? <DesignDials /> : null}
        </AppProviders>
      </body>
    </html>
  );
}
