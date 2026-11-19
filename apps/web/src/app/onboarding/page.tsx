"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useTenant } from "../../context/TenantContext";
import { generateColdStartSamples } from "../../lib/api";
import { ColdStartSample, EmojiPolicy, CaseCode } from "../../types";
import {
  Building2,
  Sliders,
  BookOpen,
  Sparkles,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  Star,
  Check,
  Edit2,
  Trash2,
  Plus,
  Shield,
  Layers,
} from "lucide-react";

export default function OnboardingWizardPage() {
  const router = useRouter();
  const { addToast } = useTenant();

  const [currentStep, setCurrentStep] = useState<number>(1);

  // Step 1: Business Profile
  const [businessName, setBusinessName] = useState<string>("Banjara Hills Kitchen & Cafe");
  const [category, setCategory] = useState<string>("Restaurant & Specialty Coffee");
  const [locationName, setLocationName] = useState<string>("Banjara Hills Flagship");
  const [city, setCity] = useState<string>("Hyderabad");
  const [ownerName, setOwnerName] = useState<string>("Rajesh Kumar");
  const [languages, setLanguages] = useState<string>("English, Hindi, Telugu");

  // Step 2: Voice & Tone
  const [formality, setFormality] = useState<number>(3);
  const [warmth, setWarmth] = useState<number>(4);
  const [emojiPolicy, setEmojiPolicy] = useState<EmojiPolicy>("minimal");
  const [replyLength, setReplyLength] = useState<"concise" | "moderate" | "detailed">("moderate");
  const [wordsToIncludeInput, setWordsToIncludeInput] = useState<string>("");
  const [wordsToInclude, setWordsToInclude] = useState<string[]>([
    "Banjara Kitchen",
    "authentic flavors",
    "fresh brew",
  ]);
  const [wordsToAvoidInput, setWordsToAvoidInput] = useState<string>("");
  const [wordsToAvoid, setWordsToAvoid] = useState<string[]>([
    "we apologize for any inconvenience",
    "as per our policy",
    "valued customer",
    "cheap",
  ]);
  const [staffNamesInput, setStaffNamesInput] = useState<string>("");
  const [staffNames, setStaffNames] = useState<string[]>(["Pooja", "Vikram", "Dr. Rao"]);

  // Step 3: Knowledge Base & FAQs
  const [hours, setHours] = useState<string>("Mon-Sun: 7:00 AM - 11:00 PM");
  const [services, setServices] = useState<string>("Artisan Filter Coffee, Wood-fired Pizza, Hyderabadi Biryani");
  const [phone, setPhone] = useState<string>("+91 40 4455 6677");
  const [email, setEmail] = useState<string>("manager@banjarakitchen.in");
  const [bookingLink, setBookingLink] = useState<string>("https://banjarakitchen.in/reserve");

  // Step 4: Cold-Start Sample Generator
  const [samples, setSamples] = useState<ColdStartSample[]>([]);
  const [hasGeneratedSamples, setHasGeneratedSamples] = useState<boolean>(false);
  const [editingSampleId, setEditingSampleId] = useState<string | null>(null);
  const [editedReplyText, setEditedReplyText] = useState<string>("");

  const handleAddKeywordInclude = () => {
    if (wordsToIncludeInput.trim() && !wordsToInclude.includes(wordsToIncludeInput.trim())) {
      setWordsToInclude([...wordsToInclude, wordsToIncludeInput.trim()]);
      setWordsToIncludeInput("");
    }
  };

  const handleAddKeywordAvoid = () => {
    if (wordsToAvoidInput.trim() && !wordsToAvoid.includes(wordsToAvoidInput.trim())) {
      setWordsToAvoid([...wordsToAvoid, wordsToAvoidInput.trim()]);
      setWordsToAvoidInput("");
    }
  };

  const handleAddStaff = () => {
    if (staffNamesInput.trim() && !staffNames.includes(staffNamesInput.trim())) {
      setStaffNames([...staffNames, staffNamesInput.trim()]);
      setStaffNamesInput("");
    }
  };

  const handleGenerateSamples = () => {
    const generated = generateColdStartSamples(
      businessName,
      category,
      `warmth ${warmth}/5, formality ${formality}/5`,
      services.split(",")[0] || "specialty dishes",
      staffNames[0] || "Elena"
    );
    setSamples(generated);
    setHasGeneratedSamples(true);
    addToast("Generated 12 cold-start sample replies across the C1-C12 case matrix!", "success");
  };

  const toggleSampleApproval = (id: string) => {
    setSamples((prev) =>
      prev.map((s) => (s.id === id ? { ...s, approved: !s.approved } : s))
    );
  };

  const startEditSample = (s: ColdStartSample) => {
    setEditingSampleId(s.id);
    setEditedReplyText(s.generated_reply);
  };

  const saveEditSample = (id: string) => {
    setSamples((prev) =>
      prev.map((s) => (s.id === id ? { ...s, generated_reply: editedReplyText } : s))
    );
    setEditingSampleId(null);
    addToast("Sample reply updated", "info");
  };

  const handleFinishOnboarding = () => {
    const approvedCount = samples.filter((s) => s.approved).length;
    addToast(
      `Onboarding Complete! ${approvedCount} approved few-shot samples indexed for ${businessName}.`,
      "success"
    );
    router.push("/reviews");
  };

  const steps = [
    { number: 1, title: "Business Profile", icon: Building2 },
    { number: 2, title: "Voice & Tone", icon: Sliders },
    { number: 3, title: "Knowledge Base", icon: BookOpen },
    { number: 4, title: "Cold-Start Samples", icon: Sparkles },
  ];

  return (
    <div className="space-y-8 max-w-4xl mx-auto">
      {/* Top Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
          <Sparkles className="w-6 h-6 text-blue-400" />
          Client Onboarding Wizard
        </h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Configure a new tenant&apos;s brand parameters, safety guardrails, and generate their few-shot sample response library.
        </p>
      </div>

      {/* Step Stepper Progress */}
      <div className="grid grid-cols-4 gap-2 border-b border-slate-800 pb-4">
        {steps.map((s) => {
          const isDone = currentStep > s.number;
          const isCurrent = currentStep === s.number;
          const Icon = s.icon;

          return (
            <div
              key={s.number}
              onClick={() => {
                // Only allow navigating to visited steps
                if (currentStep > s.number) setCurrentStep(s.number);
              }}
              className={`flex items-center gap-3 p-2.5 rounded-xl border transition-all cursor-pointer ${
                isCurrent
                  ? "border-blue-500 bg-blue-950/30 text-white"
                  : isDone
                  ? "border-slate-800 bg-slate-900/40 text-emerald-400"
                  : "border-slate-800/60 bg-slate-950/40 text-slate-500"
              }`}
            >
              <div
                className={`w-7 h-7 rounded-lg flex items-center justify-center font-bold text-xs shrink-0 ${
                  isCurrent
                    ? "bg-blue-600 text-white"
                    : isDone
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-800 text-slate-400"
                }`}
              >
                {isDone ? <Check className="w-4 h-4" /> : s.number}
              </div>
              <div className="hidden sm:block">
                <div className="text-xs font-semibold leading-tight">{s.title}</div>
                <div className="text-[10px] text-slate-400">Step {s.number} of 4</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* STEP 1: BUSINESS PROFILE */}
      {currentStep === 1 && (
        <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-6">
          <div className="space-y-1">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Building2 className="w-5 h-5 text-blue-400" /> Step 1: Business Profile
            </h2>
            <p className="text-xs text-slate-400">
              Basic brand identity and location footprint for review context grounding.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Business / Brand Name</label>
              <input
                type="text"
                value={businessName}
                onChange={(e) => setBusinessName(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Category / Industry</label>
              <input
                type="text"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Primary Location Name</label>
              <input
                type="text"
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">City & Region</label>
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Owner or General Manager Name</label>
              <input
                type="text"
                value={ownerName}
                onChange={(e) => setOwnerName(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Customer Languages</label>
              <input
                type="text"
                value={languages}
                onChange={(e) => setLanguages(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              />
              <span className="text-[10px] text-slate-500">Supports English, Indic scripts, Telugu, Hinglish, Spanish</span>
            </div>
          </div>

          <div className="flex justify-end pt-4 border-t border-slate-800">
            <button
              onClick={() => setCurrentStep(2)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold transition-colors"
            >
              Continue to Voice & Tone <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 2: VOICE & TONE */}
      {currentStep === 2 && (
        <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-6">
          <div className="space-y-1">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Sliders className="w-5 h-5 text-indigo-400" /> Step 2: Brand Voice & Personality
            </h2>
            <p className="text-xs text-slate-400">
              Calibrate formality, warmth, emoji policy, and custom phrase restrictions.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            {/* Formality Slider */}
            <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
              <div className="flex justify-between items-center text-xs">
                <span className="font-semibold text-slate-300">Formality Level</span>
                <span className="font-bold text-blue-400">
                  {formality === 1
                    ? "1 (Very Casual)"
                    : formality === 2
                    ? "2 (Casual & Approachable)"
                    : formality === 3
                    ? "3 (Conversational Professional)"
                    : formality === 4
                    ? "4 (Polished & Professional)"
                    : "5 (Formal & Strict)"}
                </span>
              </div>
              <input
                type="range"
                min="1"
                max="5"
                value={formality}
                onChange={(e) => setFormality(parseInt(e.target.value))}
                className="w-full accent-blue-500 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-slate-500">
                <span>1 - Casual</span>
                <span>3 - Balanced</span>
                <span>5 - Formal</span>
              </div>
            </div>

            {/* Warmth Slider */}
            <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
              <div className="flex justify-between items-center text-xs">
                <span className="font-semibold text-slate-300">Warmth & Empathy</span>
                <span className="font-bold text-indigo-400">
                  {warmth === 1
                    ? "1 (Direct & Concise)"
                    : warmth === 3
                    ? "3 (Warm & Friendly)"
                    : warmth === 5
                    ? "5 (Deeply Caring & Empathetic)"
                    : `${warmth} / 5`}
                </span>
              </div>
              <input
                type="range"
                min="1"
                max="5"
                value={warmth}
                onChange={(e) => setWarmth(parseInt(e.target.value))}
                className="w-full accent-indigo-500 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-slate-500">
                <span>1 - Reserved</span>
                <span>3 - Warm</span>
                <span>5 - Highly Empathetic</span>
              </div>
            </div>

            {/* Emoji Policy */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Emoji Policy</label>
              <select
                value={emojiPolicy}
                onChange={(e) => setEmojiPolicy(e.target.value as EmojiPolicy)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              >
                <option value="never">Never (Strict zero emojis)</option>
                <option value="minimal">Minimal (Max 1 tasteful emoji on 5★ only)</option>
                <option value="encouraged">Encouraged (Natural conversational emojis)</option>
              </select>
            </div>

            {/* Reply Length Preference */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Reply Length Target</label>
              <select
                value={replyLength}
                onChange={(e) => setReplyLength(e.target.value as any)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:border-blue-500 focus:outline-none"
              >
                <option value="concise">Concise (1 to 2 sentences, &lt;30 words)</option>
                <option value="moderate">Moderate (2 to 3 sentences, 30-60 words)</option>
                <option value="detailed">Detailed (3 to 4 sentences, 60-90 words)</option>
              </select>
            </div>
          </div>

          {/* Keywords and staff tags */}
          <div className="space-y-4 pt-2">
            {/* Words to Always Include */}
            <div className="space-y-2">
              <label className="text-xs font-semibold text-slate-300">
                Keywords to Weave In Naturally
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="e.g. authentic recipes, family hospitality"
                  value={wordsToIncludeInput}
                  onChange={(e) => setWordsToIncludeInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleAddKeywordInclude()}
                  className="flex-1 text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
                />
                <button
                  onClick={handleAddKeywordInclude}
                  className="px-3 py-2 rounded-lg bg-slate-800 text-xs font-semibold hover:bg-slate-700 text-slate-200"
                >
                  Add
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {wordsToInclude.map((w, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-full bg-blue-950/60 border border-blue-800 text-blue-300"
                  >
                    {w}
                    <button
                      onClick={() => setWordsToInclude(wordsToInclude.filter((_, i) => i !== idx))}
                      className="hover:text-rose-400"
                    >
                      &times;
                    </button>
                  </span>
                ))}
              </div>
            </div>

            {/* Banned Clichés & Words to Never Use */}
            <div className="space-y-2">
              <label className="text-xs font-semibold text-slate-300">
                Prohibited Clichés & Banned Words (Stage 3 Humanizer Hard Gate)
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="e.g. we apologize for any inconvenience, as per our policy"
                  value={wordsToAvoidInput}
                  onChange={(e) => setWordsToAvoidInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleAddKeywordAvoid()}
                  className="flex-1 text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
                />
                <button
                  onClick={handleAddKeywordAvoid}
                  className="px-3 py-2 rounded-lg bg-slate-800 text-xs font-semibold hover:bg-slate-700 text-slate-200"
                >
                  Add
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {wordsToAvoid.map((w, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-full bg-rose-950/50 border border-rose-800 text-rose-300"
                  >
                    {w}
                    <button
                      onClick={() => setWordsToAvoid(wordsToAvoid.filter((_, i) => i !== idx))}
                      className="hover:text-white"
                    >
                      &times;
                    </button>
                  </span>
                ))}
              </div>
            </div>

            {/* Staff Recognition Names */}
            <div className="space-y-2">
              <label className="text-xs font-semibold text-slate-300">
                Staff Members to Recognize (C10 Auto-Credit)
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="e.g. Pooja, Vikram, Dr. Rao"
                  value={staffNamesInput}
                  onChange={(e) => setStaffNamesInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleAddStaff()}
                  className="flex-1 text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
                />
                <button
                  onClick={handleAddStaff}
                  className="px-3 py-2 rounded-lg bg-slate-800 text-xs font-semibold hover:bg-slate-700 text-slate-200"
                >
                  Add
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {staffNames.map((s, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-full bg-slate-800 border border-slate-700 text-slate-200"
                  >
                    {s}
                    <button
                      onClick={() => setStaffNames(staffNames.filter((_, i) => i !== idx))}
                      className="hover:text-rose-400"
                    >
                      &times;
                    </button>
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="flex justify-between pt-4 border-t border-slate-800">
            <button
              onClick={() => setCurrentStep(1)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold"
            >
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
            <button
              onClick={() => setCurrentStep(3)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold transition-colors"
            >
              Continue to Knowledge Base <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 3: KNOWLEDGE BASE & FAQS */}
      {currentStep === 3 && (
        <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-6">
          <div className="space-y-1">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-emerald-400" /> Step 3: Grounded Knowledge Base & FAQs
            </h2>
            <p className="text-xs text-slate-400">
              Factual business information injected into Stage 2 prompt context to prevent hallucination.
            </p>
          </div>

          <div className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Operating Hours & Schedule</label>
              <input
                type="text"
                value={hours}
                onChange={(e) => setHours(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300">Core Services & Specialties</label>
              <textarea
                rows={2}
                value={services}
                onChange={(e) => setServices(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Contact Phone Number</label>
                <input
                  type="text"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Direct Support Email</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Direct Booking / Order URL</label>
                <input
                  type="url"
                  value={bookingLink}
                  onChange={(e) => setBookingLink(e.target.value)}
                  className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="flex justify-between pt-4 border-t border-slate-800">
            <button
              onClick={() => setCurrentStep(2)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold"
            >
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
            <button
              onClick={() => {
                setCurrentStep(4);
                if (!hasGeneratedSamples) {
                  handleGenerateSamples();
                }
              }}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold transition-colors"
            >
              Generate Cold-Start Samples <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 4: COLD-START SAMPLE GENERATOR */}
      {currentStep === 4 && (
        <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <h2 className="text-lg font-bold text-white flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-amber-400" /> Step 4: Cold-Start Few-Shot Library
              </h2>
              <p className="text-xs text-slate-400">
                12 simulated review scenarios across C1 through C12. Review, tweak, and approve them to initialize this client&apos;s dynamic prompt few-shot set.
              </p>
            </div>

            <button
              onClick={handleGenerateSamples}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 border border-slate-700 shrink-0"
            >
              Regenerate All 12
            </button>
          </div>

          {/* Sample Review Cards Grid */}
          <div className="space-y-4">
            {samples.map((sample) => {
              const isEditing = editingSampleId === sample.id;

              return (
                <div
                  key={sample.id}
                  className={`p-4 rounded-xl border transition-all ${
                    sample.approved
                      ? "border-slate-700 bg-slate-950/60"
                      : "border-slate-800/60 bg-slate-950/20 opacity-60"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-blue-900/50 text-blue-300 border border-blue-800">
                        {sample.case_code}
                      </span>
                      <span className="font-semibold text-xs text-slate-200">
                        {sample.name}
                      </span>
                      <div className="flex items-center text-amber-400 ml-1">
                        {Array.from({ length: 5 }).map((_, i) => (
                          <Star
                            key={i}
                            className={`w-3 h-3 ${
                              i < sample.rating ? "fill-amber-400 text-amber-400" : "text-slate-700"
                            }`}
                          />
                        ))}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <label className="flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={sample.approved}
                          onChange={() => toggleSampleApproval(sample.id)}
                          className="accent-blue-500 rounded"
                        />
                        <span>{sample.approved ? "Approved for Few-Shot" : "Excluded"}</span>
                      </label>
                    </div>
                  </div>

                  {/* Customer fake review */}
                  <div className="text-xs text-slate-400 bg-slate-900/80 p-2.5 rounded-lg border border-slate-800/80 mb-2">
                    <span className="font-semibold text-slate-300 mr-1.5">{sample.reviewer}:</span>
                    {sample.review_text ? `"${sample.review_text}"` : <span className="italic">No text (star rating only)</span>}
                  </div>

                  {/* Generated reply */}
                  <div className="p-3 rounded-lg border border-slate-800 bg-slate-900/50 space-y-2">
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span className="font-semibold text-emerald-400 flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3" /> Generated Few-Shot Target
                      </span>
                      <span className="text-[10px] text-slate-500">{sample.rationale}</span>
                    </div>

                    {isEditing ? (
                      <div className="space-y-2">
                        <textarea
                          value={editedReplyText}
                          onChange={(e) => setEditedReplyText(e.target.value)}
                          rows={3}
                          className="w-full text-xs bg-slate-950 border border-blue-500 rounded p-2 text-white focus:outline-none"
                        />
                        <div className="flex justify-end gap-2">
                          <button
                            onClick={() => setEditingSampleId(null)}
                            className="px-2.5 py-1 text-xs text-slate-400 hover:text-white"
                          >
                            Cancel
                          </button>
                          <button
                            onClick={() => saveEditSample(sample.id)}
                            className="px-3 py-1 rounded bg-blue-600 text-white text-xs font-semibold"
                          >
                            Save Sample
                          </button>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-200 leading-relaxed">
                        {sample.generated_reply}
                      </p>
                    )}

                    {!isEditing && (
                      <div className="flex justify-end pt-1">
                        <button
                          onClick={() => startEditSample(sample)}
                          className="text-[11px] text-slate-400 hover:text-blue-400 flex items-center gap-1"
                        >
                          <Edit2 className="w-3 h-3" /> Edit Sample
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="flex justify-between pt-4 border-t border-slate-800">
            <button
              onClick={() => setCurrentStep(3)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold"
            >
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
            <button
              onClick={handleFinishOnboarding}
              className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white text-xs font-bold transition-all shadow-lg shadow-emerald-950"
            >
              <Check className="w-4 h-4" /> Finish Onboarding & Deploy Tenant
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
