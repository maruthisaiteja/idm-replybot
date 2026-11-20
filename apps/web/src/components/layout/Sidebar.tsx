"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTenant } from "../../context/TenantContext";
import {
  LayoutDashboard,
  MessageSquare,
  Clock,
  AlertTriangle,
  Sparkles,
  Sliders,
  BarChart3,
  ScrollText,
  UserCheck,
  Shield,
  Layers,
  QrCode,
  ShieldAlert,
} from "lucide-react";

export function Sidebar() {
  const pathname = usePathname();
  const { activeTenant, holdCount, scheduledCount, tenantKillSwitch, globalKillSwitch } = useTenant();

  const navItems = [
    {
      label: "Dashboard",
      href: "/",
      icon: LayoutDashboard,
      exact: true,
    },
    {
      label: "Review Feed",
      href: "/reviews",
      icon: MessageSquare,
    },
    {
      label: "Hold Queue",
      href: "/hold-queue",
      icon: AlertTriangle,
      badge: holdCount > 0 ? holdCount : undefined,
      badgeColor: "bg-amber-500 text-slate-950",
    },
    {
      label: "Scheduled Queue",
      href: "/scheduled-queue",
      icon: Clock,
      badge: scheduledCount > 0 ? scheduledCount : undefined,
      badgeColor: "bg-blue-500 text-white",
    },
    {
      label: "Voice Playground",
      href: "/voice/playground",
      icon: Sparkles,
      highlight: true,
    },
    {
      label: "Onboarding Wizard",
      href: "/onboarding",
      icon: UserCheck,
    },
    {
      label: "Analytics & Export",
      href: "/analytics",
      icon: BarChart3,
    },
    {
      label: "Smart QR & Standees",
      href: "/standees",
      icon: QrCode,
      highlight: true,
    },
    {
      label: "Private Feedback",
      href: "/private-feedback",
      icon: ShieldAlert,
    },
    {
      label: "Settings & Kill Switch",
      href: "/settings",
      icon: Sliders,
    },
    {
      label: "Audit Trail",
      href: "/audit",
      icon: ScrollText,
    },
  ];

  return (
    <aside className="w-64 border-r border-slate-800 bg-slate-900/60 backdrop-blur-md flex flex-col justify-between shrink-0 min-h-[calc(100vh-4rem)]">
      <div className="p-4 space-y-6">
        {/* Navigation list */}
        <div className="space-y-1">
          <div className="px-3 pb-2 text-[10px] font-bold uppercase tracking-wider text-slate-400">
            Agency Command
          </div>
          <nav className="space-y-1">
            {navItems.map((item) => {
              const isActive = item.exact
                ? pathname === item.href
                : pathname.startsWith(item.href);

              const Icon = item.icon;

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                    isActive
                      ? "bg-blue-600/15 text-blue-400 border border-blue-500/30 font-semibold"
                      : "text-slate-300 hover:text-white hover:bg-slate-800/80"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <Icon className={`w-4 h-4 ${isActive ? "text-blue-400" : "text-slate-400"}`} />
                    <span>{item.label}</span>
                  </div>
                  {item.badge !== undefined && (
                    <span
                      className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${item.badgeColor}`}
                    >
                      {item.badge}
                    </span>
                  )}
                  {item.highlight && !isActive && (
                    <span className="w-1.5 h-1.5 rounded-full bg-indigo-400" />
                  )}
                </Link>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Tenant Context Footer Card */}
      <div className="p-4 border-t border-slate-800 bg-slate-950/40">
        <div className="rounded-xl border border-slate-800 p-3 bg-slate-900/80 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[10px] uppercase font-bold text-slate-400 flex items-center gap-1">
              <Layers className="w-3 h-3 text-blue-400" /> Tenant Scope
            </span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
              {activeTenant.industry.split(" ")[0]}
            </span>
          </div>

          <div className="font-semibold text-slate-100 text-xs truncate">
            {activeTenant.name}
          </div>

          <div className="text-[11px] text-slate-400 flex items-center justify-between">
            <span>Policy:</span>
            <span className="font-medium text-slate-200 capitalize">
              {activeTenant.settings.publishing_policy.replace("_", " ")}
            </span>
          </div>

          <div className="text-[11px] text-slate-400 flex items-center justify-between">
            <span>Automation:</span>
            {globalKillSwitch ? (
              <span className="text-rose-400 font-bold flex items-center gap-1 text-[10px]">
                <Shield className="w-3 h-3 text-rose-400" /> GLOBAL HALT
              </span>
            ) : tenantKillSwitch ? (
              <span className="text-amber-400 font-bold flex items-center gap-1 text-[10px]">
                <Shield className="w-3 h-3 text-amber-400" /> PAUSED
              </span>
            ) : (
              <span className="text-emerald-400 font-medium flex items-center gap-1 text-[10px]">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                ACTIVE
              </span>
            )}
          </div>
        </div>
      </div>
    </aside>
  );
}
