"use client";

import React from "react";
import { useTenant } from "../../context/TenantContext";
import { AlertCircle, CheckCircle2, Info, AlertTriangle, X } from "lucide-react";

export function ToastContainer() {
  const { toasts, dismissToast } = useTenant();

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-md w-full pointer-events-none">
      {toasts.map((toast) => {
        const isError = toast.type === "error";
        const isSuccess = toast.type === "success";
        const isWarning = toast.type === "warning";

        return (
          <div
            key={toast.id}
            className={`pointer-events-auto flex items-center justify-between p-3.5 rounded-lg border shadow-xl text-sm transition-all duration-300 animate-slide-down ${
              isError
                ? "bg-rose-950/90 border-rose-600 text-rose-100"
                : isWarning
                ? "bg-amber-950/90 border-amber-600 text-amber-100"
                : isSuccess
                ? "bg-emerald-950/90 border-emerald-600 text-emerald-100"
                : "bg-slate-900/90 border-slate-700 text-slate-100"
            }`}
          >
            <div className="flex items-center gap-2.5">
              {isError && <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />}
              {isWarning && <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0" />}
              {isSuccess && <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />}
              {!isError && !isWarning && !isSuccess && <Info className="w-5 h-5 text-blue-400 shrink-0" />}
              <span className="font-medium text-xs sm:text-sm">{toast.message}</span>
            </div>
            <button
              onClick={() => dismissToast(toast.id)}
              className="p-1 hover:bg-white/10 rounded transition-colors ml-2"
              title="Dismiss"
            >
              <X className="w-4 h-4 opacity-75" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
