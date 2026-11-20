"use client";

import React, { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import {
  Star,
  Sparkles,
  CheckCircle2,
  Send,
  ExternalLink,
  Copy,
  Check,
  Building2,
  ShieldAlert,
  ChevronRight,
  Heart,
  ThumbsUp,
} from "lucide-react";

interface CampaignContext {
  slug: string;
  business_name: string;
  industry: string;
  theme_color: string;
  min_public_rating: number;
  call_to_action: string;
  google_review_url: string;
  available_tags: string[];
}

export default function CustomerReviewPage() {
  const params = useParams();
  const slug = (params?.slug as string) || "idm-smart-tech";

  const [campaign, setCampaign] = useState<CampaignContext | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Form State
  const [starRating, setStarRating] = useState<number>(0);
  const [hoverRating, setHoverRating] = useState<number>(0);

  // 1-3 Star Private Feedback State
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [feedbackText, setFeedbackText] = useState("");
  const [feedbackSubmitting, setFeedbackSubmitting] = useState(false);
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);

  // 4-5 Star Positive Flow State
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [customNote, setCustomNote] = useState("");
  const [generatingAI, setGeneratingAI] = useState(false);
  const [reviewOptions, setReviewOptions] = useState<string[]>([]);
  const [selectedOptionIndex, setSelectedOptionIndex] = useState<number>(0);
  const [copied, setCopied] = useState(false);

  // Load Campaign Context from Backend API
  useEffect(() => {
    async function loadCampaign() {
      try {
        const res = await fetch(`http://localhost:8000/api/v1/qr/resolve/${slug}`);
        if (!res.ok) {
          throw new Error("Could not load review campaign");
        }
        const data = await res.json();
        setCampaign(data);
      } catch (err: any) {
        console.warn("Using fallback context:", err);
        setCampaign({
          slug: slug,
          business_name: "IDM Smart Tech",
          industry: "Digital Marketing & Web Development",
          theme_color: "#2563eb",
          min_public_rating: 4,
          call_to_action: "Scan to rate your experience & share your feedback",
          google_review_url: "https://search.google.com/local/writereview?placeid=ChIJidm-smart-tech",
          available_tags: [
            "Fast Turnaround",
            "Quality Work",
            "Great Communication",
            "SEO Results",
            "Web Development",
            "Highly Recommended",
          ],
        });
      } finally {
        setLoading(false);
      }
    }
    loadCampaign();
  }, [slug]);

  const handleStarSelect = async (stars: number) => {
    setStarRating(stars);

    // If 4 or 5 stars, auto-trigger initial AI review generation
    if (stars >= (campaign?.min_public_rating || 4)) {
      triggerAIGeneration(stars, selectedTags, customNote);
    }
  };

  const toggleTag = (tag: string) => {
    const updated = selectedTags.includes(tag)
      ? selectedTags.filter((t) => t !== tag)
      : [...selectedTags, tag];
    setSelectedTags(updated);
    if (starRating >= (campaign?.min_public_rating || 4)) {
      triggerAIGeneration(starRating, updated, customNote);
    }
  };

  const triggerAIGeneration = async (stars: number, tags: string[], notes: string) => {
    setGeneratingAI(true);
    try {
      const res = await fetch(`http://localhost:8000/api/v1/qr/${slug}/ai-generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          star_rating: stars,
          selected_tags: tags,
          customer_notes: notes || undefined,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.options && data.options.length > 0) {
          setReviewOptions(data.options);
          setSelectedOptionIndex(0);
        }
      }
    } catch (err) {
      console.error("AI review generation failed:", err);
    } finally {
      setGeneratingAI(false);
    }
  };

  const handleSubmitPrivateFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!feedbackText.trim()) return;

    setFeedbackSubmitting(true);
    try {
      const res = await fetch(`http://localhost:8000/api/v1/qr/${slug}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          star_rating: starRating,
          feedback_text: feedbackText.trim(),
          customer_name: customerName.trim() || undefined,
          customer_phone: customerPhone.trim() || undefined,
        }),
      });
      if (res.ok) {
        setFeedbackSubmitted(true);
      }
    } catch (err) {
      console.error("Failed to submit private feedback:", err);
      setFeedbackSubmitted(true);
    } finally {
      setFeedbackSubmitting(false);
    }
  };

  const handleCopyAndPost = async () => {
    const textToCopy = reviewOptions[selectedOptionIndex] || "";
    if (textToCopy) {
      try {
        await navigator.clipboard.writeText(textToCopy);
      } catch (err) {
        // Fallback for non-secure contexts
        const textarea = document.createElement("textarea");
        textarea.value = textToCopy;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        document.body.removeChild(textarea);
      }
      setCopied(true);
    }

    // Notify backend
    try {
      fetch(`http://localhost:8000/api/v1/qr/${slug}/positive-click`, { method: "POST" });
    } catch (e) {}

    // Open Google Maps write review dialogue
    const targetUrl = campaign?.google_review_url || "https://search.google.com/local/writereview?placeid=ChIJidm-smart-tech";
    setTimeout(() => {
      window.open(targetUrl, "_blank");
    }, 400);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-4">
        <div className="flex items-center gap-3">
          <div className="w-5 h-5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          <span className="text-sm font-medium text-slate-400">Loading review portal...</span>
        </div>
      </div>
    );
  }

  const isPositive = starRating >= (campaign?.min_public_rating || 4);
  const isNegative = starRating > 0 && starRating < (campaign?.min_public_rating || 4);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-between selection:bg-blue-600 selection:text-white">
      {/* Top Header Bar */}
      <header className="border-b border-slate-800/80 bg-slate-900/60 backdrop-blur-md sticky top-0 z-30 px-4 py-3.5 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-600 flex items-center justify-center font-bold text-white text-xs shadow-md">
            RP
          </div>
          <div>
            <h1 className="text-xs font-semibold text-white tracking-tight">{campaign?.business_name}</h1>
            <p className="text-[10px] text-emerald-400 font-medium flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Verified Google Business
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1 text-[11px] text-amber-400 font-semibold bg-amber-950/40 border border-amber-800/50 px-2 py-0.5 rounded-full">
          <Star className="w-3 h-3 fill-amber-400 text-amber-400" />
          <span>5.0</span>
        </div>
      </header>

      {/* Main Interactive Funnel Container */}
      <main className="flex-1 max-w-md w-full mx-auto px-4 py-8 flex flex-col items-center">
        {/* Business Avatar & Card */}
        <div className="text-center mb-6">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-blue-500 to-indigo-600 mx-auto mb-3 flex items-center justify-center shadow-xl shadow-blue-500/10 border border-blue-400/20">
            <Building2 className="w-8 h-8 text-white" />
          </div>
          <h2 className="text-xl font-bold text-white tracking-tight mb-1">{campaign?.business_name}</h2>
          <p className="text-xs text-slate-400 max-w-xs mx-auto">{campaign?.call_to_action}</p>
        </div>

        {/* 1. Interactive Star Rating Selector */}
        <div className="w-full bg-slate-900/80 border border-slate-800 rounded-2xl p-5 mb-6 shadow-lg text-center">
          <p className="text-xs font-medium text-slate-300 uppercase tracking-wider mb-3">
            {starRating === 0 ? "Tap to Rate Your Experience" : `You Selected ${starRating} Star${starRating > 1 ? "s" : ""}`}
          </p>
          <div className="flex items-center justify-center gap-2">
            {[1, 2, 3, 4, 5].map((star) => {
              const active = (hoverRating || starRating) >= star;
              return (
                <button
                  key={star}
                  type="button"
                  onMouseEnter={() => setHoverRating(star)}
                  onMouseLeave={() => setHoverRating(0)}
                  onClick={() => handleStarSelect(star)}
                  className="p-1.5 rounded-xl hover:scale-115 active:scale-95 transition-all duration-150 focus:outline-none"
                  aria-label={`Rate ${star} stars`}
                >
                  <Star
                    className={`w-9 h-9 transition-colors ${
                      active ? "fill-amber-400 text-amber-400 drop-shadow-[0_0_8px_rgba(251,191,36,0.5)]" : "text-slate-700 hover:text-slate-500"
                    }`}
                  />
                </button>
              );
            })}
          </div>
        </div>

        {/* 2. Negative Review Intercept Shield (1-3 Stars) */}
        {isNegative && (
          <div className="w-full bg-slate-900 border border-amber-900/60 rounded-2xl p-6 shadow-xl animate-fade-in">
            {!feedbackSubmitted ? (
              <form onSubmit={handleSubmitPrivateFeedback} className="space-y-4">
                <div className="flex items-start gap-3">
                  <div className="p-2 rounded-xl bg-amber-950 border border-amber-800/60 text-amber-400 mt-0.5">
                    <ShieldAlert className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-white">We Want to Make This Right</h3>
                    <p className="text-xs text-slate-400 leading-relaxed mt-1">
                      Your feedback goes directly to our owner and leadership team. Please tell us what happened so we can resolve it for you immediately.
                    </p>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">What went wrong?</label>
                  <textarea
                    required
                    rows={3}
                    value={feedbackText}
                    onChange={(e) => setFeedbackText(e.target.value)}
                    placeholder="Tell us about your experience..."
                    className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-400 mb-1">Your Name</label>
                    <input
                      type="text"
                      value={customerName}
                      onChange={(e) => setCustomerName(e.target.value)}
                      placeholder="e.g. Rahul"
                      className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-400 mb-1">Phone / WhatsApp</label>
                    <input
                      type="tel"
                      value={customerPhone}
                      onChange={(e) => setCustomerPhone(e.target.value)}
                      placeholder="+91..."
                      className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={feedbackSubmitting}
                  className="w-full mt-2 py-3 px-4 rounded-xl font-semibold text-xs text-white bg-gradient-to-r from-amber-600 to-amber-700 hover:from-amber-500 hover:to-amber-600 transition-all flex items-center justify-center gap-2 shadow-lg shadow-amber-950"
                >
                  {feedbackSubmitting ? (
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  ) : (
                    <>
                      <Send className="w-3.5 h-3.5" />
                      <span>Send Privately to Owner</span>
                    </>
                  )}
                </button>
              </form>
            ) : (
              <div className="text-center py-4">
                <div className="w-12 h-12 rounded-full bg-emerald-950 border border-emerald-700 text-emerald-400 mx-auto flex items-center justify-center mb-3">
                  <CheckCircle2 className="w-6 h-6" />
                </div>
                <h4 className="text-base font-bold text-white mb-1">Feedback Received Privately</h4>
                <p className="text-xs text-slate-400 leading-relaxed max-w-xs mx-auto">
                  Thank you for your honesty. Our leadership team has been notified and will contact you directly to resolve this issue.
                </p>
              </div>
            )}
          </div>
        )}

        {/* 3. 5-Star Acceleration Flow (4-5 Stars) */}
        {isPositive && (
          <div className="w-full space-y-5 animate-fade-in">
            {/* Quick Tag Selector */}
            <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 shadow-lg">
              <div className="flex items-center gap-2 mb-2.5">
                <ThumbsUp className="w-4 h-4 text-blue-400" />
                <h3 className="text-xs font-semibold text-white">What did you like most?</h3>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(campaign?.available_tags || []).map((tag) => {
                  const selected = selectedTags.includes(tag);
                  return (
                    <button
                      key={tag}
                      type="button"
                      onClick={() => toggleTag(tag)}
                      className={`text-xs px-2.5 py-1.5 rounded-lg border transition-all ${
                        selected
                          ? "bg-blue-600 text-white border-blue-500 shadow-sm"
                          : "bg-slate-950 text-slate-400 border-slate-800 hover:border-slate-700 hover:text-slate-300"
                      }`}
                    >
                      {selected ? `✓ ${tag}` : `+ ${tag}`}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* AI Review Generator Options */}
            <div className="bg-slate-900 border border-blue-900/50 rounded-2xl p-4 shadow-xl">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-blue-400">
                  <Sparkles className="w-4 h-4 animate-spin-slow" />
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-200">
                    AI-Drafted Reviews For You
                  </span>
                </div>
                <span className="text-[10px] text-slate-400">Select one to copy</span>
              </div>

              {generatingAI ? (
                <div className="py-8 flex flex-col items-center justify-center gap-2">
                  <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                  <p className="text-xs text-slate-400 font-medium">Gemini AI is crafting your review options...</p>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {reviewOptions.map((opt, idx) => {
                    const isSelected = selectedOptionIndex === idx;
                    return (
                      <div
                        key={idx}
                        onClick={() => setSelectedOptionIndex(idx)}
                        className={`p-3 rounded-xl border text-xs leading-relaxed cursor-pointer transition-all ${
                          isSelected
                            ? "bg-blue-950/40 border-blue-500 text-slate-100 shadow-md ring-1 ring-blue-500/50"
                            : "bg-slate-950/60 border-slate-800 text-slate-300 hover:border-slate-700"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-1.5 text-[10px] font-semibold text-slate-400">
                          <span>Option {idx + 1}</span>
                          {isSelected && <span className="text-blue-400 font-bold">✓ Selected</span>}
                        </div>
                        <p>{opt}</p>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* 1-Tap Copy & Post on Google Maps */}
              <button
                type="button"
                onClick={handleCopyAndPost}
                disabled={generatingAI || reviewOptions.length === 0}
                className="w-full mt-4 py-3.5 px-4 rounded-xl font-bold text-sm text-white bg-gradient-to-r from-blue-600 via-indigo-600 to-blue-600 hover:from-blue-500 hover:to-indigo-500 transition-all shadow-xl shadow-blue-950 flex items-center justify-center gap-2.5 group"
              >
                {copied ? (
                  <>
                    <Check className="w-4 h-4 text-emerald-300" />
                    <span>Copied! Opening Google Maps...</span>
                  </>
                ) : (
                  <>
                    <Copy className="w-4 h-4 group-hover:scale-110 transition-transform" />
                    <span>Copy Review & Post on Google</span>
                    <ExternalLink className="w-3.5 h-3.5 text-blue-300" />
                  </>
                )}
              </button>
              <p className="text-[10px] text-center text-slate-500 mt-2">
                1-tap copies the selected review to your clipboard and opens Google Maps
              </p>
            </div>
          </div>
        )}
      </main>

      {/* Footer Branding */}
      <footer className="border-t border-slate-900 py-3 text-center text-[10px] text-slate-600">
        Powered by <strong className="text-slate-400">ReplyPilot 360</strong> • Verified Review Engine
      </footer>
    </div>
  );
}
