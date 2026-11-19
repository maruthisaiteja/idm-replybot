"use client";

import React, { useState } from "react";
import { useTenant } from "../../context/TenantContext";
import { Review } from "../../types";
import { formatRelativeTime } from "../../lib/utils";
import {
  AlertTriangle,
  CheckCircle2,
  Check,
  Edit3,
  RefreshCw,
  X,
  Star,
  ShieldAlert,
  Sparkles,
  Info,
} from "lucide-react";

export default function HoldQueuePage() {
  const {
    activeTenant,
    holdReviews,
    holdCount,
    approveReview,
    skipReview,
    regenerateReply,
    updateDraftReply,
  } = useTenant();

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState<string>("");

  const handleStartEdit = (r: Review) => {
    setEditingId(r.id);
    setEditText(r.reply?.text || "");
  };

  const handleSaveEditAndApprove = (id: string, immediate: boolean) => {
    updateDraftReply(id, editText);
    approveReview(id, immediate);
    setEditingId(null);
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
              <AlertTriangle className="w-6 h-6 text-amber-400" />
              Hold & Triage Queue
            </h1>
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-amber-950 text-amber-300 border border-amber-800 font-bold">
              {holdCount} reviews awaiting human sign-off
            </span>
          </div>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Reviews flagged by safety gates, liability hazards, or client approval policies for {activeTenant.name}.
          </p>
        </div>

        {holdCount > 0 && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                holdReviews.forEach((r) => approveReview(r.id, false));
              }}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition-colors"
            >
              Approve All Non-Critical
            </button>
          </div>
        )}
      </div>

      {/* Queue items */}
      {holdReviews.length === 0 ? (
        <div className="p-16 rounded-2xl border border-slate-800 bg-slate-900/40 text-center space-y-3">
          <div className="w-12 h-12 rounded-full bg-emerald-950 border border-emerald-800 flex items-center justify-center mx-auto text-emerald-400">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h3 className="text-base font-bold text-white">All Clear! No Reviews Held</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto">
            All reviews for {activeTenant.name} have been processed, scheduled, or published according to policy.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {holdReviews.map((review) => {
            const isEditing = editingId === review.id;
            const isCritical =
              review.classification?.urgency === "critical" ||
              review.classification?.case_code === "C14" ||
              review.classification?.case_code === "C13";

            return (
              <div
                key={review.id}
                className={`p-5 rounded-2xl border transition-all space-y-4 ${
                  isCritical
                    ? "border-rose-900/70 bg-gradient-to-r from-rose-950/20 via-slate-900/90 to-slate-900/90 shadow-xl shadow-rose-950/20"
                    : "border-amber-900/60 bg-slate-900/80 shadow-lg shadow-amber-950/10"
                }`}
              >
                {/* Hold Banner Header */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 pb-3">
                  <div className="flex items-center gap-2.5">
                    <div
                      className={`p-2 rounded-lg border ${
                        isCritical
                          ? "bg-rose-950 text-rose-400 border-rose-800"
                          : "bg-amber-950 text-amber-400 border-amber-800"
                      }`}
                    >
                      <ShieldAlert className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-slate-100">
                          {review.reviewer_display_name}
                        </span>
                        <div className="flex items-center text-amber-400">
                          {Array.from({ length: 5 }).map((_, i) => (
                            <Star
                              key={i}
                              className={`w-3 h-3 ${
                                i < review.star_rating ? "fill-amber-400 text-amber-400" : "text-slate-700"
                              }`}
                            />
                          ))}
                        </div>
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {review.location_name} · Ingested {formatRelativeTime(review.review_created_at)}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span
                      className={`text-xs font-bold px-3 py-1 rounded-full border ${
                        isCritical
                          ? "bg-rose-950 text-rose-300 border-rose-700 animate-pulse"
                          : "bg-amber-950 text-amber-300 border-amber-800"
                      }`}
                    >
                      {review.hold_reason || "Requires Human Review"}
                    </span>
                    <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      {review.classification?.case_code}
                    </span>
                  </div>
                </div>

                {/* Review Content */}
                <div className="space-y-1.5">
                  <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                    Customer Public Review
                  </span>
                  {review.comment ? (
                    <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/80 text-xs sm:text-sm text-slate-100 leading-relaxed font-sans">
                      &ldquo;{review.comment}&rdquo;
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 italic">No text provided (star-only)</p>
                  )}
                </div>

                {/* Classification / Risk Triggers */}
                {review.classification && (
                  <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/40 text-xs flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-slate-400">Escalation Trigger:</span>
                      <span className="font-semibold text-slate-200">
                        {review.classification.escalation_reason || "Safety threshold gating"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-400 text-[11px]">
                      <span>Urgency: <strong className="text-white capitalize">{review.classification.urgency}</strong></span>
                      <span>·</span>
                      <span>Target Mode: <strong className="text-blue-300">{review.classification.target_reply_mode}</strong></span>
                    </div>
                  </div>
                )}

                {/* Proposed Reply & Action Panel */}
                <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60 space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold text-slate-200 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-blue-400" />
                      Proposed Reply Draft
                    </span>
                    {review.reply?.critic_score && (
                      <span className="text-[11px] text-emerald-400 font-medium">
                        Critic Safety Score: {review.reply.critic_score.safety} / 10
                      </span>
                    )}
                  </div>

                  {isEditing ? (
                    <div className="space-y-2">
                      <textarea
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        rows={3}
                        className="w-full text-xs bg-slate-900 border border-blue-500 rounded-lg p-2.5 text-white focus:outline-none"
                      />
                      <div className="flex justify-end gap-2">
                        <button
                          onClick={() => setEditingId(null)}
                          className="px-3 py-1 text-xs text-slate-400 hover:text-white"
                        >
                          Cancel
                        </button>
                        <button
                          onClick={() => handleSaveEditAndApprove(review.id, false)}
                          className="px-3 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700"
                        >
                          Save & Schedule
                        </button>
                        <button
                          onClick={() => handleSaveEditAndApprove(review.id, true)}
                          className="px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                        >
                          Save & Publish Immediately
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs sm:text-sm text-slate-200 leading-relaxed bg-slate-900/60 p-3 rounded-lg border border-slate-800">
                      {review.reply?.text}
                    </p>
                  )}

                  {!isEditing && (
                    <div className="flex flex-wrap items-center justify-between gap-3 pt-1 border-t border-slate-800">
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleStartEdit(review)}
                          className="px-2.5 py-1 rounded-lg text-xs font-medium text-slate-300 hover:bg-slate-800 flex items-center gap-1 border border-slate-700"
                        >
                          <Edit3 className="w-3.5 h-3.5" /> Inline Edit
                        </button>
                        <button
                          onClick={() => regenerateReply(review.id)}
                          className="px-2.5 py-1 rounded-lg text-xs font-medium text-slate-300 hover:bg-slate-800 flex items-center gap-1 border border-slate-700"
                        >
                          <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                        </button>
                        <button
                          onClick={() => skipReview(review.id)}
                          className="px-2.5 py-1 rounded-lg text-xs font-medium text-slate-400 hover:text-rose-400"
                        >
                          Skip / Dismiss
                        </button>
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => approveReview(review.id, false)}
                          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition-colors"
                        >
                          Approve & Schedule
                        </button>
                        <button
                          onClick={() => approveReview(review.id, true)}
                          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1 transition-colors shadow-sm"
                        >
                          <Check className="w-3.5 h-3.5" /> Publish Immediately
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
