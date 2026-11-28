"use client";

import React, { useState } from "react";
import { useTenant } from "../../context/TenantContext";
import {
  ShieldAlert,
  ShieldCheck,
  ChevronDown,
  Building2,
  AlertOctagon,
  Sparkles,
  RefreshCw,
  Bell,
  Check,
} from "lucide-react";
import Link from "next/link";

export function Navbar() {
  const {
    activeTenant,
    tenants,
    switchTenant,
    globalKillSwitch,
    toggleGlobalKillSwitch,
    tenantKillSwitch,
    toggleTenantKillSwitch,
    holdCount,
    googleStatus,
  } = useTenant();

  const [tenantDropdownOpen, setTenantDropdownOpen] = useState(false);
  const [killModalOpen, setKillModalOpen] = useState(false);

  return (
    <>
      {/* Global Emergency Banner if Kill Switch is armed */}
      {globalKillSwitch && (
        <div className="bg-rose-950/90 border-b border-rose-600 px-4 py-2 text-rose-200 text-xs sm:text-sm font-medium flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertOctagon className="w-4 h-4 text-rose-400 animate-pulse" />
            <span>
              <strong>GLOBAL KILL SWITCH IS ACTIVE:</strong> All automated GBP publishing is halted across ALL agency tenants.
            </span>
          </div>
          <button
            onClick={toggleGlobalKillSwitch}
            className="px-2.5 py-1 bg-rose-700 hover:bg-rose-600 text-white rounded text-xs font-semibold transition-colors"
          >
            Deactivate Kill Switch
          </button>
        </div>
      )}

      {/* Per-Tenant Kill Switch Alert Banner */}
      {!globalKillSwitch && tenantKillSwitch && (
        <div className="bg-amber-950/90 border-b border-amber-600 px-4 py-1.5 text-amber-200 text-xs font-medium flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-400" />
            <span>
              Kill switch active for <strong>{activeTenant.name}</strong>. Outgoing automated replies are currently paused.
            </span>
          </div>
          <button
            onClick={toggleTenantKillSwitch}
            className="px-2 py-0.5 bg-amber-700 hover:bg-amber-600 text-white rounded text-xs font-semibold"
          >
            Resume Automation
          </button>
        </div>
      )}

      {/* Main Top Navbar */}
      <header className="sticky top-0 z-40 w-full border-b border-slate-800 bg-slate-900/90 backdrop-blur-md">
        <div className="flex h-16 items-center justify-between px-4 sm:px-6">
          {/* Left: Brand & Tenant Switcher */}
          <div className="flex items-center gap-4">
            <Link href="/" className="flex items-center gap-2.5 group">
              <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center font-bold text-white text-lg shadow-md group-hover:scale-105 transition-transform">
                RP
              </div>
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="font-semibold text-slate-100 text-sm tracking-tight">ReplyPilot</span>
                  <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-blue-900/50 text-blue-400 border border-blue-800">
                    Agency
                  </span>
                </div>
                <p className="text-[11px] text-slate-400">Acme Agency Command</p>
              </div>
            </Link>

            <div className="h-6 w-[1px] bg-slate-800 mx-1 hidden sm:block" />

            {/* Tenant Selector Dropdown */}
            <div className="relative">
              <button
                onClick={() => setTenantDropdownOpen(!tenantDropdownOpen)}
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-700/80 bg-slate-800/80 hover:bg-slate-750 hover:border-slate-600 text-slate-200 transition-colors text-xs sm:text-sm"
              >
                <Building2 className="w-4 h-4 text-blue-400" />
                <div className="text-left">
                  <div className="font-semibold text-slate-100 leading-tight flex items-center gap-1.5">
                    {activeTenant.name}
                    {tenantKillSwitch && (
                      <span className="w-2 h-2 rounded-full bg-rose-500 animate-ping" title="Kill switch active" />
                    )}
                  </div>
                  <div className="text-[10px] text-slate-400 hidden sm:block">
                    {activeTenant.industry}
                  </div>
                </div>
                <ChevronDown className={`w-3.5 h-3.5 text-slate-400 transition-transform ${tenantDropdownOpen ? "rotate-180" : ""}`} />
              </button>

              {tenantDropdownOpen && (
                <>
                  <div
                    className="fixed inset-0 z-20"
                    onClick={() => setTenantDropdownOpen(false)}
                  />
                  <div className="absolute left-0 mt-2 w-72 rounded-xl border border-slate-700 bg-slate-900 shadow-2xl z-30 overflow-hidden animate-slide-down">
                    <div className="px-3 py-2 border-b border-slate-800 text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                      Switch Client Tenant
                    </div>
                    <div className="p-1 space-y-0.5 max-h-72 overflow-y-auto">
                      {tenants.map((t) => {
                        const isCurrent = t.id === activeTenant.id;
                        return (
                          <button
                            key={t.id}
                            onClick={() => {
                              switchTenant(t.id);
                              setTenantDropdownOpen(false);
                            }}
                            className={`w-full flex items-center justify-between p-2.5 rounded-lg text-left text-xs transition-colors ${
                              isCurrent
                                ? "bg-blue-600/15 text-blue-300 font-medium border border-blue-800/40"
                                : "text-slate-300 hover:bg-slate-800 hover:text-white"
                            }`}
                          >
                            <div className="space-y-0.5">
                              <div className="font-medium text-slate-100 flex items-center gap-1.5">
                                {t.name}
                              </div>
                              <div className="text-[11px] text-slate-400">
                                {t.industry} · {t.settings.publishing_policy}
                              </div>
                            </div>
                            {isCurrent && <Check className="w-4 h-4 text-blue-400" />}
                          </button>
                        );
                      })}
                    </div>
                    <div className="p-2 border-t border-slate-800 bg-slate-950/60">
                      <Link
                        href="/onboarding"
                        onClick={() => setTenantDropdownOpen(false)}
                        className="w-full flex items-center justify-center gap-1.5 py-1.5 px-3 rounded-md text-xs font-semibold text-blue-400 hover:text-blue-300 hover:bg-blue-950/40 transition-colors"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        + Onboard New Tenant
                      </Link>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Right: Status Indicators & Instant Kill Switch */}
          <div className="flex items-center gap-3">
            {/* Live Sync Status */}
            <Link
              href="/settings"
              className="hidden md:flex items-center gap-2 px-2.5 py-1 rounded-full bg-slate-800/60 border border-slate-700 text-[11px] text-slate-300 hover:border-slate-500 transition-colors"
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  globalKillSwitch || tenantKillSwitch
                    ? "bg-rose-500"
                    : googleStatus?.connected && !googleStatus.connections.some((c) => c.is_token_expired)
                    ? "bg-emerald-500 animate-pulse"
                    : "bg-amber-400"
                }`}
              />
              <span>
                {globalKillSwitch || tenantKillSwitch
                  ? "Automation: Halted"
                  : googleStatus?.connected && !googleStatus.connections.some((c) => c.is_token_expired)
                  ? "GBP: Connected"
                  : "GBP: Setup Needed"}
              </span>
            </Link>

            {/* Voice Playground Quick Test Link */}
            <Link
              href="/voice/playground"
              className="hidden lg:flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-700/80 transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
              <span>Voice Playground</span>
            </Link>

            {/* Hold Queue Quick Alert */}
            <Link
              href="/hold-queue"
              className="relative p-2 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition-colors"
              title="Hold Queue"
            >
              <Bell className="w-4 h-4" />
              {holdCount > 0 && (
                <span className="absolute top-1 right-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-500 text-[10px] font-bold text-slate-950">
                  {holdCount}
                </span>
              )}
            </Link>

            {/* Kill Switch Toggle Button */}
            <button
              onClick={() => setKillModalOpen(true)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all ${
                globalKillSwitch
                  ? "bg-rose-900/40 text-rose-300 border-rose-600 hover:bg-rose-900/60 shadow-lg shadow-rose-950"
                  : tenantKillSwitch
                  ? "bg-amber-900/40 text-amber-300 border-amber-600 hover:bg-amber-900/60"
                  : "bg-slate-800/90 text-slate-300 border-slate-700 hover:border-rose-500/50 hover:text-rose-300"
              }`}
            >
              <AlertOctagon className={`w-3.5 h-3.5 ${globalKillSwitch ? "text-rose-400 animate-pulse" : "text-slate-400"}`} />
              <span>{globalKillSwitch ? "Global Kill Active" : tenantKillSwitch ? "Tenant Paused" : "Kill Switch"}</span>
            </button>
          </div>
        </div>
      </header>

      {/* Kill Switch Modal */}
      {killModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
          <div className="w-full max-w-lg rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center gap-3 text-rose-400 mb-4">
              <div className="p-3 rounded-xl bg-rose-950 border border-rose-800">
                <AlertOctagon className="w-7 h-7" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-white">Emergency Kill Switch Controls</h3>
                <p className="text-xs text-slate-400">Instantly halt automated AI review replies</p>
              </div>
            </div>

            <p className="text-xs text-slate-300 leading-relaxed mb-5">
              The Kill Switch immediately halts outbound Google Business Profile review publishing. Incoming reviews will continue to be classified and safely held in your queue for human review.
            </p>

            <div className="space-y-4 mb-6">
              {/* Option 1: Per-Tenant Kill Switch */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-800/50 flex items-center justify-between">
                <div>
                  <h4 className="font-semibold text-slate-100 text-sm">
                    {activeTenant.name} Kill Switch
                  </h4>
                  <p className="text-xs text-slate-400">
                    Halt automation only for {activeTenant.name}
                  </p>
                </div>
                <button
                  onClick={() => toggleTenantKillSwitch()}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                    tenantKillSwitch
                      ? "bg-amber-600 hover:bg-amber-500 text-slate-950"
                      : "bg-slate-700 hover:bg-slate-600 text-slate-200"
                  }`}
                >
                  {tenantKillSwitch ? "RESUME TENANT" : "PAUSE TENANT"}
                </button>
              </div>

              {/* Option 2: Global Kill Switch */}
              <div className="p-4 rounded-xl border border-rose-900/60 bg-rose-950/30 flex items-center justify-between">
                <div>
                  <h4 className="font-semibold text-rose-200 text-sm flex items-center gap-1.5">
                    Agency-Wide Global Kill Switch
                  </h4>
                  <p className="text-xs text-slate-400">
                    Emergency pause for all {tenants.length} tenants simultaneously
                  </p>
                </div>
                <button
                  onClick={() => toggleGlobalKillSwitch()}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                    globalKillSwitch
                      ? "bg-rose-600 hover:bg-rose-500 text-white animate-pulse"
                      : "bg-rose-900/80 hover:bg-rose-800 text-rose-200 border border-rose-700"
                  }`}
                >
                  {globalKillSwitch ? "DISARM GLOBAL" : "HALT ALL TENANTS"}
                </button>
              </div>
            </div>

            <div className="flex justify-end">
              <button
                onClick={() => setKillModalOpen(false)}
                className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold transition-colors"
              >
                Close Control Panel
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
