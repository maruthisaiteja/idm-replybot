"use client";

import React, { useState, useEffect } from "react";
import { useTenant } from "../../context/TenantContext";
import {
  ShieldAlert,
  Star,
  Phone,
  Mail,
  CheckCircle2,
  Clock,
  MessageSquare,
  AlertOctagon,
  ChevronRight,
  Filter,
  Check,
  ExternalLink,
} from "lucide-react";

interface FeedbackItem {
  id: string;
  customer_name: string;
  customer_phone?: string;
  customer_email?: string;
  star_rating: number;
  feedback_text: string;
  status: "new" | "contacted" | "resolved";
  resolution_notes?: string;
  created_at: string;
}

export default function PrivateFeedbackPage() {
  const { activeTenant, addToast } = useTenant();

  const [feedbacks, setFeedbacks] = useState<FeedbackItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [selectedItem, setSelectedItem] = useState<FeedbackItem | null>(null);
  const [resolutionText, setResolutionText] = useState("");

  const fetchFeedbacks = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/v1/qr/feedbacks");
      if (res.ok) {
        const data = await res.json();
        setFeedbacks(data);
        if (data.length > 0 && !selectedItem) {
          setSelectedItem(data[0]);
        }
      }
    } catch (e) {
      console.warn("Could not fetch feedbacks:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchFeedbacks();
  }, []);

  const handleUpdateStatus = async (id: string, newStatus: string) => {
    try {
      const res = await fetch(`http://localhost:8000/api/v1/qr/feedbacks/${id}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: newStatus,
          resolution_notes: resolutionText || undefined,
        }),
      });
      if (res.ok) {
        addToast(`Feedback marked as ${newStatus}`, "success");
        fetchFeedbacks();
        if (selectedItem && selectedItem.id === id) {
          setSelectedItem({
            ...selectedItem,
            status: newStatus as any,
            resolution_notes: resolutionText || selectedItem.resolution_notes,
          });
        }
      }
    } catch (e) {
      addToast("Failed to update status", "error");
    }
  };

  const filtered = feedbacks.filter((fb) => {
    if (statusFilter !== "all" && fb.status !== statusFilter) return false;
    return true;
  });

  const countNew = feedbacks.filter((f) => f.status === "new").length;
  const countResolved = feedbacks.filter((f) => f.status === "resolved").length;

  return (
    <div className="space-y-8 animate-fade-in pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="p-2 rounded-xl bg-amber-950/60 border border-amber-800 text-amber-400">
              <ShieldAlert className="w-5 h-5" />
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-slate-100">Private Feedback Inbox</h1>
          </div>
          <p className="text-xs text-slate-400">
            1 to 3 star ratings intercepted by your Smart QR standee before they could reach Google Maps.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-950/50 border border-emerald-800 text-emerald-400 text-xs font-semibold">
            <CheckCircle2 className="w-4 h-4" />
            <span>Google Rating Shield Active</span>
          </div>
        </div>
      </div>

      {/* KPI Ribbon */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
          <p className="text-xs text-slate-400 mb-1">Total Intercepted Reviews</p>
          <div className="text-2xl font-bold text-white">{feedbacks.length}</div>
          <p className="text-[11px] text-emerald-400 mt-1">100% prevented from reaching Google</p>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
          <p className="text-xs text-slate-400 mb-1">Action Required (New)</p>
          <div className="text-2xl font-bold text-amber-400">{countNew}</div>
          <p className="text-[11px] text-amber-400 mt-1">Customers waiting for resolution</p>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
          <p className="text-xs text-slate-400 mb-1">Successfully Resolved</p>
          <div className="text-2xl font-bold text-blue-400">{countResolved}</div>
          <p className="text-[11px] text-blue-400 mt-1">Disputes turned into loyal customers</p>
        </div>
      </div>

      {/* Main Inbox View: List (Left) + Detail & Resolution Panel (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left List */}
        <div className="lg:col-span-6 space-y-4">
          {/* Status Tabs */}
          <div className="flex items-center gap-2 border-b border-slate-800 pb-2">
            {[
              { id: "all", label: "All Intercepts" },
              { id: "new", label: `New (${countNew})` },
              { id: "contacted", label: "In Progress" },
              { id: "resolved", label: "Resolved" },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setStatusFilter(tab.id)}
                className={`text-xs px-3 py-1.5 rounded-lg font-medium transition-colors ${
                  statusFilter === tab.id
                    ? "bg-slate-800 text-white font-semibold"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {filtered.length === 0 ? (
            <div className="p-10 rounded-2xl border border-slate-800 bg-slate-900/40 text-center">
              <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
              <p className="text-sm font-semibold text-slate-200">No negative feedback in this view</p>
              <p className="text-xs text-slate-500 mt-1">Your Smart QR standee has not intercepted any new complaints.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {filtered.map((fb) => {
                const isSelected = selectedItem?.id === fb.id;
                return (
                  <div
                    key={fb.id}
                    onClick={() => {
                      setSelectedItem(fb);
                      setResolutionText(fb.resolution_notes || "");
                    }}
                    className={`p-4 rounded-xl border cursor-pointer transition-all ${
                      isSelected
                        ? "bg-slate-800/90 border-blue-500 shadow-md ring-1 ring-blue-500/40"
                        : "bg-slate-900/60 border-slate-800 hover:border-slate-700 hover:bg-slate-850"
                    }`}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-xs text-white">{fb.customer_name}</span>
                        <div className="flex items-center text-amber-400 text-xs">
                          {[...Array(fb.star_rating)].map((_, i) => (
                            <Star key={i} className="w-3 h-3 fill-amber-400" />
                          ))}
                        </div>
                      </div>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider ${
                          fb.status === "new"
                            ? "bg-rose-950/80 text-rose-300 border border-rose-800"
                            : fb.status === "contacted"
                            ? "bg-amber-950/80 text-amber-300 border border-amber-800"
                            : "bg-emerald-950/80 text-emerald-300 border border-emerald-800"
                        }`}
                      >
                        {fb.status}
                      </span>
                    </div>

                    <p className="text-xs text-slate-300 line-clamp-2 leading-relaxed mb-2.5">
                      "{fb.feedback_text}"
                    </p>

                    <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-800/60">
                      <span>{fb.customer_phone || "No phone provided"}</span>
                      <span>{new Date(fb.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Detail & Resolution Panel */}
        <div className="lg:col-span-6">
          {selectedItem ? (
            <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/80 space-y-5 sticky top-24">
              <div className="flex items-start justify-between pb-4 border-b border-slate-800">
                <div>
                  <h3 className="text-base font-bold text-white">{selectedItem.customer_name}</h3>
                  <div className="flex items-center gap-1.5 text-amber-400 mt-1">
                    {[...Array(selectedItem.star_rating)].map((_, i) => (
                      <Star key={i} className="w-3.5 h-3.5 fill-amber-400" />
                    ))}
                    <span className="text-xs text-slate-400 ml-1">
                      ({selectedItem.star_rating} of 5 Star Experience)
                    </span>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs text-slate-400">
                    {new Date(selectedItem.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </span>
                </div>
              </div>

              {/* Customer Comment */}
              <div>
                <label className="block text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                  Private Customer Feedback
                </label>
                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-200 leading-relaxed font-mono">
                  "{selectedItem.feedback_text}"
                </div>
              </div>

              {/* Quick Customer Contact Actions */}
              <div>
                <label className="block text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2">
                  Customer Contact Actions
                </label>
                <div className="flex items-center gap-3">
                  {selectedItem.customer_phone ? (
                    <>
                      <a
                        href={`tel:${selectedItem.customer_phone}`}
                        className="flex-1 flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white transition-colors"
                      >
                        <Phone className="w-3.5 h-3.5" />
                        <span>Call Customer</span>
                      </a>
                      <a
                        href={`https://wa.me/${selectedItem.customer_phone.replace(/[^0-9]/g, "")}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex-1 flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl text-xs font-semibold bg-emerald-950 hover:bg-emerald-900 border border-emerald-700 text-emerald-300 transition-colors"
                      >
                        <MessageSquare className="w-3.5 h-3.5" />
                        <span>WhatsApp Message</span>
                      </a>
                    </>
                  ) : (
                    <span className="text-xs text-slate-500 italic">No direct phone provided</span>
                  )}
                </div>
              </div>

              {/* Resolution Workflow */}
              <div className="pt-4 border-t border-slate-800 space-y-3">
                <label className="block text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                  Update Resolution Status
                </label>
                <textarea
                  rows={2}
                  value={resolutionText}
                  onChange={(e) => setResolutionText(e.target.value)}
                  placeholder="Add internal resolution notes (e.g. Offered 10% discount on next project)..."
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500"
                />
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleUpdateStatus(selectedItem.id, "contacted")}
                    className="flex-1 py-2 px-3 rounded-lg text-xs font-semibold bg-amber-600/80 hover:bg-amber-600 text-white transition-colors"
                  >
                    Mark In Progress
                  </button>
                  <button
                    onClick={() => handleUpdateStatus(selectedItem.id, "resolved")}
                    className="flex-1 py-2 px-3 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-colors"
                  >
                    Mark as Resolved ✓
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="p-10 rounded-2xl border border-slate-800 bg-slate-900/40 text-center text-slate-500 text-xs">
              Select an item to view full feedback and resolution actions.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
