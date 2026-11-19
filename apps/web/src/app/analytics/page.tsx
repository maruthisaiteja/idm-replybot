"use client";

import React, { useState } from "react";
import { useTenant } from "../../context/TenantContext";
import { getAnalyticsData } from "../../lib/api";
import {
  BarChart3,
  Download,
  TrendingUp,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Star,
  FileSpreadsheet,
  PieChart,
} from "lucide-react";

export default function AnalyticsPage() {
  const { activeTenant, reviews, addToast } = useTenant();
  const [data] = useState(() => getAnalyticsData(activeTenant.id));

  const handleExportCSV = () => {
    // Generate clean CSV string from reviews data
    const headers = [
      "Review ID",
      "Customer Name",
      "Star Rating",
      "Status",
      "Case Code",
      "Sentiment",
      "Review Comment",
      "Reply Text",
      "Human Likeness Score",
      "Review Ingested At",
    ];

    const rows = reviews.map((r) => [
      `"${r.google_review_id}"`,
      `"${r.reviewer_display_name.replace(/"/g, '""')}"`,
      r.star_rating,
      `"${r.status}"`,
      `"${r.classification?.case_code || "N/A"}"`,
      `"${r.classification?.sentiment || "N/A"}"`,
      `"${(r.comment || "").replace(/"/g, '""')}"`,
      `"${(r.reply?.text || "").replace(/"/g, '""')}"`,
      r.reply?.critic_score?.human_likeness || "N/A",
      `"${r.review_created_at}"`,
    ]);

    const csvContent =
      "data:text/csv;charset=utf-8," +
      [headers.join(","), ...rows.map((e) => e.join(","))].join("\n");

    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute(
      "download",
      `replypilot_reviews_${activeTenant.slug}_${new Date().toISOString().split("T")[0]}.csv`
    );
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    addToast(`Exported ${reviews.length} reviews to CSV!`, "success");
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-800">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-blue-400" />
            Performance Analytics &amp; Reports
          </h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Review ingestion velocity, automation coverage, response SLAs, and sentiment breakdown for {activeTenant.name}.
          </p>
        </div>

        <button
          onClick={handleExportCSV}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold transition-all shadow-md shadow-blue-950"
        >
          <FileSpreadsheet className="w-4 h-4" />
          Export Reviews Dataset (.CSV)
        </button>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Ingestion */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
          <span className="text-xs font-semibold text-slate-400">Total Ingested Reviews</span>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">{data.total_reviews}</span>
            <span className="text-xs font-semibold text-emerald-400 flex items-center">
              <TrendingUp className="w-3 h-3 mr-0.5" /> +14.2%
            </span>
          </div>
          <div className="text-[11px] text-slate-500">Last 30 days throughput</div>
        </div>

        {/* Reply Rate */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
          <span className="text-xs font-semibold text-slate-400">Automated Reply Rate</span>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-emerald-400">
              {data.reply_rate_percentage}%
            </span>
            <span className="text-[10px] uppercase font-bold text-slate-400 bg-slate-800 px-1.5 py-0.5 rounded">
              High Trust
            </span>
          </div>
          <div className="text-[11px] text-slate-500">1,184 published / 1,248 reviews</div>
        </div>

        {/* Latency */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
          <span className="text-xs font-semibold text-slate-400">Avg Time to Reply</span>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">{data.avg_reply_time_hours} hrs</span>
            <span className="text-xs text-slate-400 font-mono">jittered</span>
          </div>
          <div className="text-[11px] text-slate-500">Target window: 1h - 6h delay</div>
        </div>

        {/* Holds */}
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
          <span className="text-xs font-semibold text-slate-400">Reviews Held for Gating</span>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-amber-400">{data.held_reviews_count}</span>
            <span className="text-xs text-slate-400">held</span>
          </div>
          <div className="text-[11px] text-slate-500">Safety, abusive &amp; low-star holds</div>
        </div>
      </div>

      {/* Charts Section: Rating Breakdown & Sentiment Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Star Rating Breakdown Bar Chart */}
        <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Star className="w-4 h-4 text-amber-400 fill-amber-400" /> Rating Breakdown
              </h3>
              <p className="text-xs text-slate-400">Distribution across 1 to 5 star ratings</p>
            </div>
            <span className="text-xs font-mono font-bold text-slate-300">
              Avg Rating: 4.8★
            </span>
          </div>

          <div className="space-y-3 pt-1">
            {data.rating_breakdown.map((item) => (
              <div key={item.stars} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-slate-300 flex items-center gap-1">
                    {item.stars} Stars ({item.percentage}%)
                  </span>
                  <span className="text-slate-400 font-mono">{item.count} reviews</span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-slate-950 overflow-hidden border border-slate-800">
                  <div
                    className={`h-full rounded-full transition-all duration-700 ${
                      item.stars >= 4
                        ? "bg-emerald-500"
                        : item.stars === 3
                        ? "bg-amber-500"
                        : "bg-rose-500"
                    }`}
                    style={{ width: `${item.percentage}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Sentiment Distribution */}
        <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <PieChart className="w-4 h-4 text-indigo-400" /> Customer Sentiment Breakdown
              </h3>
              <p className="text-xs text-slate-400">Stage 1 NLP triaging classification</p>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-2 text-center">
            <div className="p-4 rounded-xl border border-emerald-900/60 bg-emerald-950/20 space-y-1">
              <div className="text-[10px] uppercase font-bold text-emerald-400">Positive</div>
              <div className="text-2xl font-bold text-white">
                {data.sentiment_distribution.positive}%
              </div>
              <div className="text-[11px] text-slate-400">Praise &amp; Delights</div>
            </div>

            <div className="p-4 rounded-xl border border-amber-900/60 bg-amber-950/20 space-y-1">
              <div className="text-[10px] uppercase font-bold text-amber-400">Neutral</div>
              <div className="text-2xl font-bold text-white">
                {data.sentiment_distribution.neutral}%
              </div>
              <div className="text-[11px] text-slate-400">Inquiries &amp; Mixed</div>
            </div>

            <div className="p-4 rounded-xl border border-rose-900/60 bg-rose-950/20 space-y-1">
              <div className="text-[10px] uppercase font-bold text-rose-400">Negative</div>
              <div className="text-2xl font-bold text-white">
                {data.sentiment_distribution.negative}%
              </div>
              <div className="text-[11px] text-slate-400">Complaints &amp; Holds</div>
            </div>
          </div>

          <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/50 text-xs text-slate-300 leading-relaxed">
            <strong>Key Insight:</strong> 92% of reviews fall within the 4-5★ auto-publish band, requiring zero manual intervention while maintaining 100% brand consistency.
          </div>
        </div>
      </div>

      {/* Case Matrix Distribution Breakdown */}
      <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
        <div className="border-b border-slate-800 pb-3">
          <h3 className="text-base font-bold text-white">Case Matrix Distribution (C1 - C14)</h3>
          <p className="text-xs text-slate-400">
            Breakdown of review typologies routed through ReplyPilot&apos;s tailored prompt strategies.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {data.case_distribution.map((c) => (
            <div
              key={c.case_code}
              className="p-3 rounded-xl border border-slate-800 bg-slate-950/60 flex items-center justify-between text-xs"
            >
              <div className="space-y-0.5">
                <div className="flex items-center gap-1.5 font-bold text-slate-200">
                  <span className="font-mono text-blue-400">{c.case_code}:</span>
                  <span>{c.case_name}</span>
                </div>
                <div className="text-[11px] text-slate-400">{c.percentage}% of total volume</div>
              </div>
              <div className="font-mono font-bold text-sm text-slate-100">{c.count}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
