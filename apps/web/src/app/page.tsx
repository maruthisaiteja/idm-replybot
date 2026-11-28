"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useTenant } from "../context/TenantContext";
import {
  MessageSquare,
  Clock,
  AlertTriangle,
  CheckCircle2,
  TrendingUp,
  Sparkles,
  Shield,
  ArrowUpRight,
  UserCheck,
  Star,
  Check,
  X,
  RefreshCw,
  Edit3,
  Building,
} from "lucide-react";
import { formatRelativeTime } from "../lib/utils";

export default function DashboardOverview() {
  const {
    activeTenant,
    reviews,
    holdReviews,
    scheduledReviews,
    holdCount,
    scheduledCount,
    approveReview,
    updateDraftReply,
    skipReview,
    regenerateReply,
    globalKillSwitch,
    tenantKillSwitch,
    analyticsData,
    googleStatus,
    automationStatus,
    syncingLocation,
    connectGoogle,
    syncLocationReviews,
    runAutomationNow,
  } = useTenant();

  const [editingReviewId, setEditingReviewId] = useState<string | null>(null);
  const [editText, setEditText] = useState<string>("");

  const handleStartEdit = (id: string, initialText: string) => {
    setEditingReviewId(id);
    setEditText(initialText);
  };

  const handleSaveEdit = (id: string) => {
    updateDraftReply(id, editText, true);
    setEditingReviewId(null);
  };

  const hasExpiredToken = Boolean(googleStatus?.connections?.some((c) => c.is_token_expired));
  const isGoogleReady = Boolean(googleStatus?.connected && !hasExpiredToken);
  const locationCount = googleStatus?.locations?.length || 0;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-white">
              {activeTenant.name} Overview
            </h1>
            <span className="text-xs px-2 py-0.5 rounded-full bg-blue-900/40 text-blue-300 border border-blue-800">
              {activeTenant.industry}
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Autonomous Google Business Profile review triage, safety guardrails, and voice response management.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Link
            href="/voice/playground"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white transition-colors shadow-sm"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Voice Playground
          </Link>
          <Link
            href="/onboarding"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition-colors"
          >
            <UserCheck className="w-3.5 h-3.5 text-blue-400" />
            Onboard New Client
          </Link>
        </div>
      </div>

      {/* Google Business Profile Live Status Banner */}
      <div
        className={`p-4 rounded-xl border flex flex-col md:flex-row md:items-center justify-between gap-4 ${
          isGoogleReady
            ? "border-emerald-800/60 bg-emerald-950/20"
            : "border-amber-700/60 bg-amber-950/20"
        }`}
      >
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs font-bold text-white">
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                isGoogleReady ? "bg-emerald-400 animate-pulse" : "bg-amber-400"
              }`}
            />
            {isGoogleReady
              ? `Google Business Profile Connected (${locationCount} location${locationCount === 1 ? "" : "s"})`
              : hasExpiredToken
              ? "Google OAuth Token Expired — Reconnect Required"
              : "Google Business Profile Not Connected Yet"}
          </div>
          <p className="text-[11px] text-slate-300">
            {automationStatus?.last_google_error
              ? `Last Google API notice: ${automationStatus.last_google_error}`
              : automationStatus?.running
              ? `Background auto-reply loop active (${automationStatus.cycle_count} cycles, polls every ${automationStatus.poll_interval_seconds}s).`
              : "Connect your Google Business Profile account in Settings to sync reviews and publish replies online."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            onClick={() => connectGoogle()}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-colors"
          >
            {googleStatus?.connected ? "Reconnect Google" : "Connect Google"}
          </button>
          <button
            onClick={() => syncLocationReviews()}
            disabled={syncingLocation || !googleStatus?.connected}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-50 flex items-center gap-1"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncingLocation ? "animate-spin" : ""}`} />
            Sync Now
          </button>
          <button
            onClick={() => runAutomationNow()}
            disabled={syncingLocation}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-700 disabled:opacity-50"
          >
            Run Cycle
          </button>
        </div>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Reviews */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 shadow-sm relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Total Reviews Ingested</span>
            <div className="p-2 rounded-lg bg-blue-950 border border-blue-800/60 text-blue-400">
              <MessageSquare className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">{analyticsData.total_reviews}</span>
            <span className="text-xs font-semibold text-emerald-400 flex items-center">
              <TrendingUp className="w-3 h-3 mr-0.5" /> {analyticsData.published_reviews_count} published
            </span>
          </div>
          <div className="mt-2 text-[11px] text-slate-400">
            Across {locationCount} linked Google location{locationCount === 1 ? "" : "s"}
          </div>
        </div>

        {/* Automated Reply Rate */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 shadow-sm relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Automated Reply Rate</span>
            <div className="p-2 rounded-lg bg-emerald-950 border border-emerald-800/60 text-emerald-400">
              <CheckCircle2 className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-emerald-400">
              {analyticsData.reply_rate_percentage.toFixed(1)}%
            </span>
            <span className="text-[10px] uppercase font-bold text-slate-400 bg-slate-800 px-1.5 py-0.5 rounded">
              {activeTenant.settings.publishing_policy}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-slate-400">
            {analyticsData.scheduled_reviews_count} queued · {reviews.length} active records
          </div>
        </div>

        {/* Avg Reply Latency */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 shadow-sm relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Avg Reply Latency</span>
            <div className="p-2 rounded-lg bg-indigo-950 border border-indigo-800/60 text-indigo-400">
              <Clock className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {analyticsData.avg_reply_time_hours.toFixed(1)} hrs
            </span>
            <span className="text-xs font-medium text-slate-400">humanized jitter</span>
          </div>
          <div className="mt-2 text-[11px] text-slate-400">
            Window: {activeTenant.settings.delay_window_hours_min}h - {activeTenant.settings.delay_window_hours_max}h (active: {activeTenant.settings.active_hours_start} - {activeTenant.settings.active_hours_end})
          </div>
        </div>

        {/* Action Needed / Hold Queue */}
        <div className={`p-4 rounded-xl border shadow-sm relative overflow-hidden ${
          holdCount > 0 ? "border-amber-700/60 bg-amber-950/20" : "border-slate-800 bg-slate-900/60"
        }`}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Requires Human Review</span>
            <div className={`p-2 rounded-lg border ${
              holdCount > 0 ? "bg-amber-900/40 border-amber-600 text-amber-300" : "bg-slate-800 border-slate-700 text-slate-400"
            }`}>
              <AlertTriangle className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className={`text-2xl font-bold ${holdCount > 0 ? "text-amber-400" : "text-white"}`}>
              {holdCount}
            </span>
            <Link
              href="/hold-queue"
              className="text-xs font-semibold text-amber-400 hover:text-amber-300 flex items-center ml-auto"
            >
              Open Queue <ArrowUpRight className="w-3.5 h-3.5 ml-0.5" />
            </Link>
          </div>
          <div className="mt-2 text-[11px] text-slate-400">
            {holdCount > 0 ? "Safety, abusive, or low-star gating" : "No pending holds at this time"}
          </div>
        </div>
      </div>

      {/* Main Grid: Urgent Action Items & Scheduled Queue Preview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column (2 cols): Hold Queue Urgent Items */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <span>Held for Human Approval</span>
                {holdCount > 0 && (
                  <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-amber-500 text-slate-950">
                    {holdCount} Action Required
                  </span>
                )}
              </h2>
              <p className="text-xs text-slate-400">
                Reviews paused by policy threshold, health risk flags, or customer edits.
              </p>
            </div>
            <Link
              href="/hold-queue"
              className="text-xs font-medium text-blue-400 hover:text-blue-300 flex items-center gap-1"
            >
              View All Held ({holdCount})
            </Link>
          </div>

          {holdReviews.length === 0 ? (
            <div className="p-8 rounded-xl border border-slate-800 bg-slate-900/40 text-center space-y-2">
              <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto" />
              <h4 className="text-sm font-semibold text-slate-200">Hold Queue is Clear</h4>
              <p className="text-xs text-slate-400 max-w-sm mx-auto">
                All incoming reviews have been safely automated according to {activeTenant.name}&apos;s publishing policy.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {holdReviews.slice(0, 3).map((review) => {
                const isEditing = editingReviewId === review.id;

                return (
                  <div
                    key={review.id}
                    className="p-4 rounded-xl border border-amber-900/40 bg-slate-900/80 hover:border-amber-700/60 transition-all space-y-3"
                  >
                    {/* Header line: Reviewer, Rating, Hold Reason badge */}
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <div className="w-7 h-7 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center font-bold text-xs text-slate-200">
                          {review.reviewer_name[0]}
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-slate-100 flex items-center gap-1.5">
                            {review.reviewer_display_name}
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
                          <div className="text-[10px] text-slate-400">
                            {review.location_name} · {formatRelativeTime(review.review_created_at)}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-950 text-amber-300 border border-amber-800">
                          {review.hold_reason || "Requires Review"}
                        </span>
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                          {review.classification?.case_code}
                        </span>
                      </div>
                    </div>

                    {/* Review text */}
                    {review.comment ? (
                      <p className="text-xs text-slate-300 bg-slate-950/60 p-2.5 rounded-lg border border-slate-800 leading-relaxed">
                        &ldquo;{review.comment}&rdquo;
                      </p>
                    ) : (
                      <p className="text-xs text-slate-400 italic">No text provided (star-only rating)</p>
                    )}

                    {/* AI Draft Reply with quick action */}
                    <div className="p-3 rounded-lg border border-slate-800 bg-slate-950/40 space-y-2">
                      <div className="flex items-center justify-between text-[11px] text-slate-400">
                        <span className="font-semibold text-blue-400 flex items-center gap-1">
                          <Sparkles className="w-3 h-3" /> Proposed Reply
                        </span>
                        <span>Mode: {review.classification?.target_reply_mode}</span>
                      </div>

                      {isEditing ? (
                        <div className="space-y-2">
                          <textarea
                            value={editText}
                            onChange={(e) => setEditText(e.target.value)}
                            rows={3}
                            className="w-full text-xs bg-slate-900 border border-blue-500 rounded p-2 text-white focus:outline-none"
                          />
                          <div className="flex justify-end gap-2">
                            <button
                              onClick={() => setEditingReviewId(null)}
                              className="px-2.5 py-1 rounded text-xs text-slate-400 hover:text-white"
                            >
                              Cancel
                            </button>
                            <button
                              onClick={() => handleSaveEdit(review.id)}
                              className="px-3 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
                            >
                              Save & Publish
                            </button>
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs text-slate-200 leading-relaxed">
                          {review.reply?.text || "Generating draft response..."}
                        </p>
                      )}

                      {!isEditing && (
                        <div className="pt-1 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80">
                          <div className="flex items-center gap-1">
                            <button
                              onClick={() => handleStartEdit(review.id, review.reply?.text || "")}
                              className="px-2 py-1 rounded text-[11px] font-medium text-slate-300 hover:bg-slate-800 flex items-center gap-1"
                            >
                              <Edit3 className="w-3 h-3" /> Edit
                            </button>
                            <button
                              onClick={() => regenerateReply(review.id)}
                              className="px-2 py-1 rounded text-[11px] font-medium text-slate-300 hover:bg-slate-800 flex items-center gap-1"
                            >
                              <RefreshCw className="w-3 h-3" /> Regenerate
                            </button>
                            <button
                              onClick={() => skipReview(review.id)}
                              className="px-2 py-1 rounded text-[11px] font-medium text-slate-400 hover:text-rose-400 hover:bg-slate-800"
                            >
                              Skip
                            </button>
                          </div>

                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => approveReview(review.id, false)}
                              className="px-2.5 py-1 rounded text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                            >
                              Approve & Schedule
                            </button>
                            <button
                              onClick={() => approveReview(review.id, true)}
                              className="px-2.5 py-1 rounded text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1"
                            >
                              <Check className="w-3.5 h-3.5" /> Publish Now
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

        {/* Right Column: Scheduled Countdown & Quick Health */}
        <div className="space-y-6">
          {/* Scheduled Queue Box */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Clock className="w-4 h-4 text-blue-400" />
                Scheduled Dispatch Queue
              </h3>
              <Link
                href="/scheduled-queue"
                className="text-xs font-semibold text-blue-400 hover:text-blue-300"
              >
                {scheduledCount} pending
              </Link>
            </div>
            <p className="text-xs text-slate-400">
              Approved replies awaiting randomized delay window to maintain natural human-like cadence.
            </p>

            {scheduledReviews.length === 0 ? (
              <div className="p-4 text-center text-xs text-slate-400 bg-slate-950/40 rounded-lg">
                No replies currently in schedule window.
              </div>
            ) : (
              <div className="space-y-2">
                {scheduledReviews.slice(0, 3).map((r) => (
                  <div
                    key={r.id}
                    className="p-3 rounded-lg border border-slate-800 bg-slate-950/50 space-y-1.5"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-200">{r.reviewer_display_name}</span>
                      <span className="font-mono text-[11px] text-blue-400">
                        {r.reply?.scheduled_publish_at
                          ? `In ~${Math.max(1, Math.round((new Date(r.reply.scheduled_publish_at).getTime() - Date.now()) / 60000))}m`
                          : "Scheduled"}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400 line-clamp-2">
                      {r.reply?.text}
                    </p>
                  </div>
                ))}
              </div>
            )}

            <Link
              href="/scheduled-queue"
              className="w-full flex items-center justify-center gap-1.5 py-1.5 rounded-lg border border-slate-700 bg-slate-800 text-xs font-semibold text-slate-200 hover:bg-slate-700 transition-colors"
            >
              Open Scheduled Queue
            </Link>
          </div>

          {/* AI Pipeline Health & Guardrails */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Shield className="w-4 h-4 text-emerald-400" />
              Multi-Stage Guardrails Status
            </h3>

            <div className="space-y-2.5 text-xs">
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="text-slate-400">Stage 1: Classification & Triaging</span>
                <span className="font-semibold text-emerald-400">C1-C14 Active</span>
              </div>
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="text-slate-400">Stage 2: Structure Randomizer</span>
                <span className="font-semibold text-emerald-400">0.82 Entropy</span>
              </div>
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="text-slate-400">Stage 3: Critic & Cliché Banning</span>
                <span className="font-semibold text-emerald-400">100% Brand Safe</span>
              </div>
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="text-slate-400">Automated Kill Switch</span>
                <span className={globalKillSwitch || tenantKillSwitch ? "text-rose-400 font-bold" : "text-emerald-400"}>
                  {globalKillSwitch ? "GLOBAL HALTED" : tenantKillSwitch ? "TENANT PAUSED" : "ARMED / NORMAL"}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
