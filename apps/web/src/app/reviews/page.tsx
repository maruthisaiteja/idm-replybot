"use client";

import React, { useState } from "react";
import { useTenant } from "../../context/TenantContext";
import { Review, CaseCode, ReviewStatus } from "../../types";
import { formatRelativeTime } from "../../lib/utils";
import {
  MessageSquare,
  Search,
  Filter,
  Star,
  CheckCircle2,
  Clock,
  AlertTriangle,
  RefreshCw,
  Edit2,
  Check,
  Eye,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";

export default function ReviewFeedPage() {
  const {
    activeTenant,
    reviews,
    approveReview,
    skipReview,
    regenerateReply,
    updateDraftReply,
  } = useTenant();

  const [ratingFilter, setRatingFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [caseFilter, setCaseFilter] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [selectedReview, setSelectedReview] = useState<Review | null>(null);
  const [editingReviewId, setEditingReviewId] = useState<string | null>(null);
  const [editText, setEditText] = useState<string>("");

  const handleStartEdit = (review: Review) => {
    setEditingReviewId(review.id);
    setEditText(review.reply?.text || "");
  };

  const handleSaveEdit = (reviewId: string) => {
    updateDraftReply(reviewId, editText);
    setEditingReviewId(null);
  };

  const filteredReviews = reviews.filter((r) => {
    if (ratingFilter !== "all" && r.star_rating !== parseInt(ratingFilter)) {
      return false;
    }
    if (statusFilter !== "all" && r.status !== statusFilter) {
      return false;
    }
    if (caseFilter !== "all" && r.classification?.case_code !== caseFilter) {
      return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchName = r.reviewer_display_name.toLowerCase().includes(q);
      const matchComment = (r.comment || "").toLowerCase().includes(q);
      const matchReply = (r.reply?.text || "").toLowerCase().includes(q);
      if (!matchName && !matchComment && !matchReply) return false;
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-800">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <MessageSquare className="w-6 h-6 text-blue-400" />
            Review Feed
          </h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Google Business Profile review stream, classification breakdown, and live response statuses for {activeTenant.name}.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span className="font-semibold text-slate-200">{filteredReviews.length}</span> reviews matching filters
        </div>
      </div>

      {/* Filter Bar */}
      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
        <div className="flex flex-col md:flex-row items-center gap-3">
          {/* Search bar */}
          <div className="relative flex-1 w-full">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search by customer name, review text, or reply keyword..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full text-xs pl-9 pr-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
            />
          </div>

          {/* Quick Clear */}
          {(ratingFilter !== "all" || statusFilter !== "all" || caseFilter !== "all" || searchQuery) && (
            <button
              onClick={() => {
                setRatingFilter("all");
                setStatusFilter("all");
                setCaseFilter("all");
                setSearchQuery("");
              }}
              className="text-xs text-slate-400 hover:text-white shrink-0 px-2 py-1"
            >
              Reset Filters
            </button>
          )}
        </div>

        {/* Filters Row */}
        <div className="flex flex-wrap items-center gap-3 pt-1 text-xs">
          {/* Rating Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Rating:</span>
            <select
              value={ratingFilter}
              onChange={(e) => setRatingFilter(e.target.value)}
              className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-200 focus:outline-none"
            >
              <option value="all">All Stars (1 - 5)</option>
              <option value="5">5 Stars only</option>
              <option value="4">4 Stars only</option>
              <option value="3">3 Stars only</option>
              <option value="2">2 Stars only</option>
              <option value="1">1 Star only</option>
            </select>
          </div>

          {/* Status Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Status:</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-200 focus:outline-none"
            >
              <option value="all">All Statuses</option>
              <option value="published">Published</option>
              <option value="scheduled">Scheduled</option>
              <option value="held">Held (Needs Human)</option>
              <option value="already_replied">Already Replied / Skipped</option>
            </select>
          </div>

          {/* Case Matrix Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Case Code:</span>
            <select
              value={caseFilter}
              onChange={(e) => setCaseFilter(e.target.value)}
              className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-200 focus:outline-none"
            >
              <option value="all">All Cases (C1 - C14)</option>
              <option value="C1">C1: 5★ Detailed Praise</option>
              <option value="C2">C2: 5★ Star-Only</option>
              <option value="C3">C3: 5★ Short Text</option>
              <option value="C4">C4: 4★ Mild Suggestion</option>
              <option value="C5">C5: 3★ Mixed Review</option>
              <option value="C6">C6: 1-2★ Real Complaint</option>
              <option value="C8">C8: Customer Question</option>
              <option value="C9">C9: Multilingual / Indic</option>
              <option value="C10">C10: Staff Member Mention</option>
              <option value="C13">C13: Abusive / Competitor</option>
              <option value="C14">C14: Safety Hazard</option>
            </select>
          </div>
        </div>
      </div>

      {/* Review List */}
      <div className="space-y-4">
        {filteredReviews.length === 0 ? (
          <div className="p-12 text-center rounded-2xl border border-slate-800 bg-slate-900/40 text-slate-400 space-y-2">
            <p className="font-semibold text-slate-300">No reviews found matching these filters</p>
            <p className="text-xs">Try selecting a different rating or clearing your search term.</p>
          </div>
        ) : (
          filteredReviews.map((review) => {
            const isEditing = editingReviewId === review.id;
            const isHeld = review.status === "held" || review.classification?.requires_human_review;
            const isScheduled = review.status === "scheduled";
            const isPublished = review.status === "published";

            return (
              <div
                key={review.id}
                className={`p-5 rounded-2xl border transition-all space-y-4 ${
                  isHeld
                    ? "border-amber-900/50 bg-slate-900/90 shadow-lg shadow-amber-950/20"
                    : "border-slate-800 bg-slate-900/70 hover:border-slate-700"
                }`}
              >
                {/* Header: Customer Info, Star Rating, Status Badges */}
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center font-bold text-sm text-slate-200">
                      {review.reviewer_name[0]}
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
                              className={`w-3.5 h-3.5 ${
                                i < review.star_rating ? "fill-amber-400 text-amber-400" : "text-slate-700"
                              }`}
                            />
                          ))}
                        </div>
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {review.location_name} · {formatRelativeTime(review.review_created_at)}
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {/* Status Pill */}
                    {isPublished && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-950 text-emerald-400 border border-emerald-800">
                        <CheckCircle2 className="w-3 h-3" /> Published
                      </span>
                    )}
                    {isScheduled && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-blue-950 text-blue-400 border border-blue-800">
                        <Clock className="w-3 h-3" /> Scheduled
                      </span>
                    )}
                    {isHeld && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-amber-950 text-amber-300 border border-amber-800">
                        <AlertTriangle className="w-3 h-3" /> Needs Human Review
                      </span>
                    )}

                    {/* Case Badge */}
                    {review.classification && (
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-800 text-blue-300 border border-slate-700">
                        {review.classification.case_code}
                      </span>
                    )}

                    {/* View Details modal button */}
                    <button
                      onClick={() => setSelectedReview(review)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
                      title="Inspect Pipeline Details"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Review Text */}
                {review.comment ? (
                  <p className="text-xs sm:text-sm text-slate-200 bg-slate-950/70 p-3 rounded-xl border border-slate-800 leading-relaxed">
                    &ldquo;{review.comment}&rdquo;
                  </p>
                ) : (
                  <p className="text-xs text-slate-400 italic">No text provided (star rating only)</p>
                )}

                {/* Topics & Language Tags */}
                {review.classification?.topics && review.classification.topics.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="text-slate-500 font-medium">Topics:</span>
                    {review.classification.topics.map((topic, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded bg-slate-800/80 text-slate-300 border border-slate-700 text-[10px]"
                      >
                        #{topic}
                      </span>
                    ))}
                    {review.classification.language !== "en" && (
                      <span className="px-2 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800 text-[10px] font-mono">
                        lang: {review.classification.language}
                      </span>
                    )}
                  </div>
                )}

                {/* Reply Box */}
                {review.reply && (
                  <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-bold text-slate-300 flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5 text-blue-400" />
                        {review.reply.author_type === "ai" ? "ReplyPilot AI Draft" : "Admin Approved Reply"}
                      </span>
                      {review.reply.critic_score && (
                        <span className="text-[11px] text-emerald-400 font-medium">
                          Critic Score: {review.reply.critic_score.human_likeness}/10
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
                            onClick={() => setEditingReviewId(null)}
                            className="px-3 py-1 text-xs text-slate-400 hover:text-white"
                          >
                            Cancel
                          </button>
                          <button
                            onClick={() => handleSaveEdit(review.id)}
                            className="px-3 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
                          >
                            Save Draft
                          </button>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs sm:text-sm text-slate-200 leading-relaxed">
                        {review.reply.text}
                      </p>
                    )}

                    {/* Actions Row */}
                    {!isEditing && (
                      <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800">
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => handleStartEdit(review)}
                            className="px-2.5 py-1 rounded text-xs font-medium text-slate-300 hover:bg-slate-800 flex items-center gap-1"
                          >
                            <Edit2 className="w-3 h-3" /> Edit Reply
                          </button>
                          <button
                            onClick={() => regenerateReply(review.id)}
                            className="px-2.5 py-1 rounded text-xs font-medium text-slate-300 hover:bg-slate-800 flex items-center gap-1"
                          >
                            <RefreshCw className="w-3 h-3" /> Regenerate
                          </button>
                          <button
                            onClick={() => skipReview(review.id)}
                            className="px-2.5 py-1 rounded text-xs font-medium text-slate-400 hover:text-rose-400"
                          >
                            Skip
                          </button>
                        </div>

                        {review.status !== "published" && (
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => approveReview(review.id, false)}
                              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                            >
                              Approve & Schedule
                            </button>
                            <button
                              onClick={() => approveReview(review.id, true)}
                              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1"
                            >
                              <Check className="w-3.5 h-3.5" /> Publish Immediately
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Pipeline Inspection Modal */}
      {selectedReview && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
          <div className="w-full max-w-xl rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-white">Pipeline Diagnostic Inspector</h3>
                <p className="text-xs text-slate-400">
                  Review ID: {selectedReview.google_review_id}
                </p>
              </div>
              <button
                onClick={() => setSelectedReview(null)}
                className="text-slate-400 hover:text-white p-1"
              >
                &times;
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
                <span className="font-semibold text-slate-300">Customer Feedback:</span>
                <p className="text-slate-200 italic">
                  {selectedReview.comment || "(No text provided)"}
                </p>
              </div>

              {selectedReview.classification && (
                <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
                  <span className="font-semibold text-blue-400">Stage 1 Classification Details:</span>
                  <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-300">
                    <div>Case: {selectedReview.classification.case_code} ({selectedReview.classification.case_name})</div>
                    <div>Sentiment: {selectedReview.classification.sentiment}</div>
                    <div>Urgency: {selectedReview.classification.urgency}</div>
                    <div>Language: {selectedReview.classification.language}</div>
                    <div>Confidence: {(selectedReview.classification.confidence_score * 100).toFixed(0)}%</div>
                    <div>Requires Human Review: {selectedReview.classification.requires_human_review ? "YES" : "NO"}</div>
                  </div>
                  {selectedReview.classification.escalation_reason && (
                    <div className="text-amber-300 text-[11px] pt-1">
                      Reason: {selectedReview.classification.escalation_reason}
                    </div>
                  )}
                </div>
              )}

              {selectedReview.reply && (
                <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
                  <span className="font-semibold text-emerald-400">Stage 3 Critic & Delivery:</span>
                  <p className="text-slate-200">{selectedReview.reply.text}</p>
                  <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-400 pt-1">
                    <div>Status: {selectedReview.reply.status}</div>
                    <div>Author: {selectedReview.reply.author_type}</div>
                    {selectedReview.reply.critic_score && (
                      <div>Human Likeness: {selectedReview.reply.critic_score.human_likeness} / 10</div>
                    )}
                    {selectedReview.reply.similarity_score !== undefined && (
                      <div>Semantic Distance: {selectedReview.reply.similarity_score}</div>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setSelectedReview(null)}
                className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
