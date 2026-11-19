"use client";

import React, { useState } from "react";
import { useTenant } from "../../context/TenantContext";
import { AuditEvent } from "../../types";
import { formatRelativeTime } from "../../lib/utils";
import {
  ScrollText,
  Search,
  Filter,
  ShieldAlert,
  ShieldCheck,
  Cpu,
  User,
  Info,
  ExternalLink,
  Code2,
} from "lucide-react";

export default function AuditLogPage() {
  const { auditLogs, activeTenant } = useTenant();
  const [search, setSearch] = useState("");
  const [actorFilter, setActorFilter] = useState("all");
  const [selectedEvent, setSelectedEvent] = useState<AuditEvent | null>(null);

  const filteredLogs = auditLogs.filter((log) => {
    if (actorFilter !== "all" && log.actor_type !== actorFilter) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      const matchAction = log.action.toLowerCase().includes(q);
      const matchActor = log.actor.toLowerCase().includes(q);
      const matchEntity = log.entity_type.toLowerCase().includes(q);
      const matchId = log.entity_id.toLowerCase().includes(q);
      if (!matchAction && !matchActor && !matchEntity && !matchId) return false;
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-800">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <ScrollText className="w-6 h-6 text-blue-400" />
            Security &amp; Pipeline Audit Trail
          </h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Immutable audit log tracking all AI automated dispatches, kill switch activations, human approvals, and policy updates.
          </p>
        </div>

        <div className="text-xs text-slate-400 font-mono">
          {filteredLogs.length} audit records found
        </div>
      </div>

      {/* Filter & Search Bar */}
      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search by action, actor, or entity..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full text-xs pl-9 pr-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
          />
        </div>

        <div className="flex items-center gap-2">
          <select
            value={actorFilter}
            onChange={(e) => setActorFilter(e.target.value)}
            className="text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-slate-200 focus:outline-none"
          >
            <option value="all">All Actors</option>
            <option value="ai_pipeline">AI Pipeline</option>
            <option value="agency_admin">Agency Admin</option>
            <option value="system">System Guardrail</option>
          </select>
        </div>
      </div>

      {/* Logs Table / Card list */}
      <div className="space-y-3">
        {filteredLogs.map((log) => {
          const isKillSwitch = log.action.includes("kill_switch");
          const isAI = log.actor_type === "ai_pipeline";
          const isAdmin = log.actor_type === "agency_admin";

          return (
            <div
              key={log.id}
              className={`p-4 rounded-xl border transition-all space-y-2 ${
                isKillSwitch
                  ? "border-rose-900/60 bg-rose-950/20"
                  : "border-slate-800 bg-slate-900/70 hover:border-slate-700"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className={`p-1.5 rounded-lg border text-xs font-semibold ${
                      isKillSwitch
                        ? "bg-rose-950 text-rose-400 border-rose-800"
                        : isAdmin
                        ? "bg-blue-950 text-blue-400 border-blue-800"
                        : "bg-slate-800 text-slate-300 border-slate-700"
                    }`}
                  >
                    {isAI ? <Cpu className="w-3.5 h-3.5" /> : <User className="w-3.5 h-3.5" />}
                  </span>

                  <div>
                    <span className="font-mono text-xs font-bold text-slate-100">
                      {log.action}
                    </span>
                    <div className="text-[11px] text-slate-400">
                      Actor: <strong className="text-slate-300">{log.actor}</strong>
                      {log.tenant_name && ` · Scope: ${log.tenant_name}`}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <div className="text-right text-[11px] text-slate-400">
                    <div>{new Date(log.timestamp).toLocaleTimeString()}</div>
                    <div className="text-[10px] text-slate-500 font-mono">
                      {log.ip_address || "system"}
                    </div>
                  </div>

                  <button
                    onClick={() => setSelectedEvent(log)}
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs flex items-center gap-1"
                    title="View JSON Payload"
                  >
                    <Code2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* Details summary */}
              <div className="text-xs text-slate-300 bg-slate-950/50 p-2.5 rounded-lg border border-slate-800/80 font-mono text-[11px]">
                entity: {log.entity_type} ({log.entity_id}) | details: {JSON.stringify(log.details)}
              </div>
            </div>
          );
        })}
      </div>

      {/* JSON Viewer Modal */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
          <div className="w-full max-w-lg rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Code2 className="w-5 h-5 text-blue-400" />
                Audit Event JSON Payload
              </h3>
              <button
                onClick={() => setSelectedEvent(null)}
                className="text-slate-400 hover:text-white"
              >
                &times;
              </button>
            </div>

            <pre className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-blue-300 font-mono text-xs overflow-x-auto max-h-96">
              {JSON.stringify(selectedEvent, null, 2)}
            </pre>

            <div className="flex justify-end">
              <button
                onClick={() => setSelectedEvent(null)}
                className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
