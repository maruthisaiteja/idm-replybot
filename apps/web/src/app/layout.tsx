import React from "react";
import "./globals.css";
import { TenantProvider } from "../context/TenantContext";
import { AppShell } from "../components/layout/AppShell";

export const metadata = {
  title: "ReplyPilot | Agency Review Response Command Center",
  description: "Autonomous, brand-safe, and multi-tenant review management for marketing agencies.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#0b0f19] text-slate-100 antialiased selection:bg-blue-600 selection:text-white">
        <TenantProvider>
          <AppShell>{children}</AppShell>
        </TenantProvider>
      </body>
    </html>
  );
}
