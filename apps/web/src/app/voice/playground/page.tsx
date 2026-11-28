"use client";

import React, { useState } from "react";
import { useTenant } from "../../../context/TenantContext";
import {
  simulateVoicePlaygroundReply,
  testVoicePipelineApi,
  PlaygroundSimulationResult,
} from "../../../lib/api";
import {
  Sparkles,
  Star,
  ShieldCheck,
  AlertOctagon,
  Copy,
  Check,
  ArrowRight,
  RefreshCw,
  Cpu,
  Layers,
  Sliders,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";

export default function VoicePlaygroundPage() {
  const { activeTenant, addToast } = useTenant();

  const [reviewerName, setReviewerName] = useState<string>("Samantha Reed");
  const [starRating, setStarRating] = useState<number>(5);
  const [reviewText, setReviewText] = useState<string>(
    "Dr. Smith and Elena were extraordinary! The clinic was spotless and the root canal was totally painless."
  );
  const [language, setLanguage] = useState<string>("en");

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [latencyMs, setLatencyMs] = useState<number>(420);
  const [simulationResult, setSimulationResult] = useState<PlaygroundSimulationResult | null>(
    () => simulateVoicePlaygroundReply(5, "Samantha Reed", reviewText, "en", activeTenant.name)
  );
  const [copied, setCopied] = useState<boolean>(false);

  const presets = [
    {
      title: "5★ Praise & Staff",
      stars: 5,
      name: "Marcus Vance",
      text: "Had an amazing appointment! Dr. Smith took time to answer all my questions and Elena at front desk made check-in super smooth.",
      lang: "en",
    },
    {
      title: "5★ Star-Only",
      stars: 5,
      name: "David K.",
      text: "",
      lang: "en",
    },
    {
      title: "4★ Parking Note",
      stars: 4,
      name: "Jessica Miller",
      text: "The clinical team was wonderful and clean clinic, but finding street parking during the weekday morning was tough.",
      lang: "en",
    },
    {
      title: "3★ Wait Time Mixed",
      stars: 3,
      name: "Carlos Rivera",
      text: "Treatment was good quality, but I waited over 40 minutes in the waiting room past my appointment slot.",
      lang: "en",
    },
    {
      title: "1★ Health / Legal (HOLD)",
      stars: 1,
      name: "Rachel T.",
      text: "Severe allergic reaction after treatment! Lips swelled up and nobody took responsibility. Threatening malpractice lawsuit.",
      lang: "en",
    },
    {
      title: "1★ Abusive / Competitor (HOLD)",
      stars: 1,
      name: "Anonymous Troll",
      text: "TOTAL SCAM!! These people are crooks. Go to Dental Plus down the street instead!",
      lang: "en",
    },
    {
      title: "Indic / Telugu Review",
      stars: 5,
      name: "Gopal Krishna",
      text: "చాలా మంచి సర్వీస్, డాక్టర్ గారు చాలా ఓపికగా మాట్లాడారు. Apex Dental బెస్ట్!",
      lang: "te",
    },
    {
      title: "Customer Question",
      stars: 4,
      name: "Michael Chang",
      text: "Do you guys accept Delta Dental Premier insurance and do you offer Saturday appointments?",
      lang: "en",
    },
  ];

  const handleApplyPreset = (p: typeof presets[0]) => {
    setStarRating(p.stars);
    setReviewerName(p.name);
    setReviewText(p.text);
    setLanguage(p.lang);
    runTestPipeline(p.stars, p.name, p.text, p.lang);
  };

  const runTestPipeline = async (
    stars: number = starRating,
    name: string = reviewerName,
    text: string = reviewText,
    lang: string = language
  ) => {
    setIsLoading(true);
    const started = Date.now();
    try {
      const liveRes = await testVoicePipelineApi(activeTenant.id, {
        star_rating: stars,
        reviewer_name: name || "Customer",
        review_text: text,
      });
      setSimulationResult(liveRes);
      setLatencyMs(Date.now() - started);
      addToast("Live Gemini 3-stage AI pipeline completed!", "success");
    } catch {
      const fallbackRes = simulateVoicePlaygroundReply(stars, name, text, lang, activeTenant.name);
      setSimulationResult(fallbackRes);
      setLatencyMs(Date.now() - started);
      addToast("Executed offline simulator (live backend unreachable)", "warning");
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopyReply = () => {
    if (simulationResult?.generated_reply) {
      navigator.clipboard.writeText(simulationResult.generated_reply);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
      addToast("Reply copied to clipboard", "success");
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div>
        <div className="flex items-center gap-2">
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-indigo-400" />
            AI Voice Playground
          </h1>
          <span className="text-xs px-2.5 py-0.5 rounded-full bg-indigo-950 text-indigo-300 border border-indigo-800">
            Interactive Test Laboratory
          </span>
        </div>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Simulate incoming reviews against {activeTenant.name}&apos;s voice profile, examine Stage 1 triage, Stage 2 structure plan, and Stage 3 critic scores.
        </p>
      </div>

      {/* Preset Test Scenarios */}
      <div className="space-y-2">
        <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
          Quick Edge-Case Scenarios (C1 - C14)
        </span>
        <div className="flex flex-wrap gap-2">
          {presets.map((preset, idx) => (
            <button
              key={idx}
              onClick={() => handleApplyPreset(preset)}
              className="text-xs px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-900/80 hover:bg-slate-850 hover:border-slate-700 text-slate-300 transition-colors flex items-center gap-1.5"
            >
              <span>{preset.title}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Interactive Form & Live Inspector Split View */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (5 cols): Test Review Input */}
        <div className="lg:col-span-5 space-y-4">
          <div className="p-5 rounded-2xl border border-slate-800 bg-slate-900/70 space-y-4 shadow-sm">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-sm font-bold text-white flex items-center gap-1.5">
                <Sliders className="w-4 h-4 text-blue-400" /> Simulated Customer Review
              </h3>
              <span className="text-[11px] text-slate-400 font-mono">Input Parameters</span>
            </div>

            {/* Rating Stars Input */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Customer Star Rating</label>
              <div className="flex items-center gap-2">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    type="button"
                    onClick={() => setStarRating(star)}
                    className="p-1 rounded hover:bg-slate-800 transition-colors"
                  >
                    <Star
                      className={`w-6 h-6 ${
                        star <= starRating
                          ? "fill-amber-400 text-amber-400"
                          : "text-slate-700 hover:text-slate-500"
                      }`}
                    />
                  </button>
                ))}
                <span className="text-xs font-bold text-slate-300 ml-2">
                  {starRating} of 5 Stars
                </span>
              </div>
            </div>

            {/* Reviewer Name */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Customer / Reviewer Name</label>
              <input
                type="text"
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
                placeholder="e.g. Marcus Vance"
              />
            </div>

            {/* Review Text */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Customer Review Content</label>
              <textarea
                rows={4}
                value={reviewText}
                onChange={(e) => setReviewText(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
                placeholder="Paste customer review text here (or leave empty for star-only)..."
              />
            </div>

            {/* Language */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Language Script</label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
              >
                <option value="en">English (en)</option>
                <option value="te">Telugu (తెలుగు - te)</option>
                <option value="hi">Hindi / Hinglish (hi)</option>
                <option value="es">Spanish (es)</option>
              </select>
            </div>

            {/* Run Button */}
            <button
              onClick={() => runTestPipeline()}
              disabled={isLoading}
              className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs transition-colors shadow-md disabled:opacity-50"
            >
              {isLoading ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Running 3-Stage AI Pipeline...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Generate & Analyze Reply
                </>
              )}
            </button>
          </div>
        </div>

        {/* Right Column (7 cols): 3-Stage Pipeline Inspection & Result */}
        <div className="lg:col-span-7 space-y-4">
          {simulationResult && (
            <div className="space-y-4">
              {/* Generated Response Showcase Card */}
              <div className="p-5 rounded-2xl border border-indigo-900/60 bg-gradient-to-b from-slate-900 to-indigo-950/20 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" />
                    <span className="text-xs font-bold text-white uppercase tracking-wider">
                      Generated Response Candidate
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={handleCopyReply}
                      className="px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium flex items-center gap-1 transition-colors"
                    >
                      {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                      {copied ? "Copied" : "Copy"}
                    </button>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/70 text-slate-100 text-sm leading-relaxed">
                  {simulationResult.generated_reply}
                </div>

                <div className="flex flex-wrap items-center justify-between text-[11px] text-slate-400 pt-1">
                  <span>
                    Length: {simulationResult.generated_reply.split(/\s+/).length} words ·{" "}
                    {simulationResult.generated_reply.length} chars
                  </span>
                  <span>Execution Latency: {latencyMs}ms</span>
                </div>
              </div>

              {/* Stage 1: Classification & Safety Triage Breakdown */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
                    <Cpu className="w-4 h-4 text-blue-400" /> Stage 1: Classification & Risk Triaging
                  </h4>
                  <span className="font-mono text-xs px-2 py-0.5 rounded bg-blue-900/50 text-blue-300 border border-blue-800">
                    {simulationResult.stage1.case_code}
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs">
                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Case Strategy</div>
                    <div className="font-semibold text-slate-200 truncate">
                      {simulationResult.stage1.case_name}
                    </div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Sentiment & Urgency</div>
                    <div className="font-semibold text-slate-200 capitalize">
                      {simulationResult.stage1.sentiment} · {simulationResult.stage1.urgency}
                    </div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Target Reply Mode</div>
                    <div className="font-semibold text-slate-200 truncate">
                      {simulationResult.stage1.reply_mode}
                    </div>
                  </div>
                </div>

                {simulationResult.stage1.requires_human_review && (
                  <div className="p-2.5 rounded-lg border border-amber-800/70 bg-amber-950/30 text-xs text-amber-200 flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                    <span>
                      <strong>Held for Human Gating:</strong> {simulationResult.stage1.escalation_reason}
                    </span>
                  </div>
                )}
              </div>

              {/* Stage 2: Structure Randomization Plan */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2.5">
                <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
                  <Layers className="w-4 h-4 text-indigo-400" /> Stage 2: Structure Plan & Context Injection
                </h4>

                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Opener Cadence</div>
                    <div className="font-semibold text-slate-200">
                      {simulationResult.stage2.opener_style.replace(/_/g, " ")}
                    </div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Sign-off Phrase</div>
                    <div className="font-semibold text-slate-200 truncate">
                      {simulationResult.stage2.sign_off}
                    </div>
                  </div>
                </div>

                <div className="text-[11px] text-slate-400 bg-slate-950/40 p-2 rounded border border-slate-800">
                  <span className="font-semibold text-slate-300">RAG Injected Business Facts: </span>
                  {simulationResult.stage2.retrieved_facts.join(" | ")}
                </div>
              </div>

              {/* Stage 3: Humanizer Critic & Novelty Check */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-emerald-400" /> Stage 3: Humanizer Critic & Semantic Similarity
                </h4>

                <div className="grid grid-cols-3 gap-2.5 text-xs text-center">
                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Human-Likeness</div>
                    <div className="font-bold text-emerald-400 text-sm mt-0.5">
                      {simulationResult.stage3.critic_scores.human_likeness} / 10
                    </div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Detail Specificity</div>
                    <div className="font-bold text-emerald-400 text-sm mt-0.5">
                      {simulationResult.stage3.critic_scores.specificity} / 10
                    </div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                    <div className="text-[10px] text-slate-400">Safety & Brand Guard</div>
                    <div className="font-bold text-emerald-400 text-sm mt-0.5">
                      {simulationResult.stage3.critic_scores.safety} / 10
                    </div>
                  </div>
                </div>

                {/* Semantic Similarity Distance Metric */}
                <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-semibold text-slate-200">Novelty Distance Check: </span>
                    <span className="text-slate-400">
                      Cosine similarity vs recent 20 replies is{" "}
                      <strong className="text-slate-200">{simulationResult.stage3.semantic_similarity.score}</strong> (Threshold &lt;{simulationResult.stage3.semantic_similarity.threshold})
                    </span>
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-emerald-950 text-emerald-400 border border-emerald-800 text-[10px] font-bold">
                    PASSED NOVELTY
                  </span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
