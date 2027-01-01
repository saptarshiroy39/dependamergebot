import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { GeistSerif } from "geist/font/serif";
import "./globals.css";

export const viewport: Viewport = {
  themeColor: "#0e0d0b",
};

export const metadata: Metadata = {
  title: "dependamergebot",
  description:
    "Zero-YAML GitHub App that auto-merges dependabot[bot] PRs after your delay.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`font-mono antialiased ${GeistSans.variable} ${GeistMono.variable} ${GeistSerif.variable}`}
    >
      <body className="grid min-h-svh place-items-center bg-background p-5 font-mono text-sm text-foreground">
        <main className="w-full max-w-[29rem] rounded-[0.625rem] border border-border bg-card p-7">
          {children}
        </main>
      </body>
    </html>
  );
}
