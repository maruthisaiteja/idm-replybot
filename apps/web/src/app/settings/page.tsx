"use client";

import React, { useState, useEffect } from "react";
import { useTenant } from "../../context/TenantContext";
import { EmojiPolicy, PublishingPolicy } from "../../types";
import {
  Sliders,
  Shield,
  AlertOctagon,
  BookOpen,
  Ban,
  Clock,
  Save,
  Plus,
  Trash2,
  Check,
  Building,
  RefreshCw,
  Link2,
} from "lucide-react";

export default function SettingsPage() {
  const {
    activeTenant,
    globalKillSwitch,
    toggleGlobalKillSwitch,
    tenantKillSwitch,
    toggleTenantKillSwitch,
    voiceProfile,
    updateVoiceProfile,
    bannedPhrases,
    addBannedPhrase,
    toggleBannedPhrase,
    deleteBannedPhrase,
    knowledgeEntries,
    addKnowledgeEntry,
    toggleKnowledgeEntry,
    deleteKnowledgeEntry,
    updatePublishingPolicy,
    googleStatus,
    automationStatus,
    syncingLocation,
    refreshData,
    connectGoogle,
    syncLocationReviews,
    runAutomationNow,
    registerPubSub,
    addToast,
  } = useTenant();

  // Local state for Voice Profile
  const [formality, setFormality] = useState(voiceProfile.formality_level);
  const [warmth, setWarmth] = useState(voiceProfile.warmth_level);
  const [emoji, setEmoji] = useState<EmojiPolicy>(voiceProfile.emoji_policy);
  const [signOff, setSignOff] = useState(voiceProfile.sign_off_phrase || "");
  const [instructions, setInstructions] = useState(voiceProfile.special_instructions || "");

  // Local state for Publishing Policy
  const [policy, setPolicy] = useState<PublishingPolicy>(activeTenant.settings.publishing_policy);
  const [minDelay, setMinDelay] = useState(activeTenant.settings.delay_window_hours_min);
  const [maxDelay, setMaxDelay] = useState(activeTenant.settings.delay_window_hours_max);
  const [activeStart, setActiveStart] = useState(activeTenant.settings.active_hours_start);
  const [activeEnd, setActiveEnd] = useState(activeTenant.settings.active_hours_end);
  const [dailyCap, setDailyCap] = useState(activeTenant.settings.daily_reply_cap);

  // New Banned Phrase Input
  const [newPhrase, setNewPhrase] = useState("");
  const [matchType, setMatchType] = useState<"exact" | "contains" | "regex">("contains");
  const [replacement, setReplacement] = useState("");

  // New Knowledge Base Entry Input
  const [kbTitle, setKbTitle] = useState("");
  const [kbContent, setKbContent] = useState("");
  const [kbCategory, setKbCategory] = useState<any>("general");

  useEffect(() => {
    setFormality(voiceProfile.formality_level);
    setWarmth(voiceProfile.warmth_level);
    setEmoji(voiceProfile.emoji_policy);
    setSignOff(voiceProfile.sign_off_phrase || "");
    setInstructions(voiceProfile.special_instructions || "");
  }, [voiceProfile]);

  useEffect(() => {
    setPolicy(activeTenant.settings.publishing_policy);
    setMinDelay(activeTenant.settings.delay_window_hours_min);
    setMaxDelay(activeTenant.settings.delay_window_hours_max);
    setActiveStart(activeTenant.settings.active_hours_start);
    setActiveEnd(activeTenant.settings.active_hours_end);
    setDailyCap(activeTenant.settings.daily_reply_cap);
  }, [activeTenant]);

  const handleSaveVoice = () => {
    updateVoiceProfile({
      formality_level: formality,
      warmth_level: warmth,
      emoji_policy: emoji,
      sign_off_phrase: signOff,
      special_instructions: instructions,
    });
  };

  const handleSavePolicy = () => {
    updatePublishingPolicy(policy, {
      delay_window_hours_min: minDelay,
      delay_window_hours_max: maxDelay,
      active_hours_start: activeStart,
      active_hours_end: activeEnd,
      daily_reply_cap: dailyCap,
    });
  };

  const handleAddBannedPhrase = () => {
    if (!newPhrase.trim()) return;
    addBannedPhrase(newPhrase.trim(), matchType, replacement.trim() || undefined);
    setNewPhrase("");
    setReplacement("");
  };

  const handleAddKB = () => {
    if (!kbTitle.trim() || !kbContent.trim()) return;
    addKnowledgeEntry({
      title: kbTitle.trim(),
      content: kbContent.trim(),
      category: kbCategory,
      is_active: true,
    });
    setKbTitle("");
    setKbContent("");
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
          <Sliders className="w-6 h-6 text-blue-400" />
          Settings & Guardrails
        </h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Brand voice profiles, prohibited clichés, grounded knowledge base, and automated publishing policies for{" "}
          <strong className="text-slate-200">{activeTenant.name}</strong>.
        </p>
      </div>

      {/* SECTION 0: GOOGLE BUSINESS PROFILE & LIVE AUTOMATION */}
      <div className="p-6 rounded-2xl border border-blue-900/50 bg-slate-900/70 space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-800 pb-3">
          <div className="space-y-0.5">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Link2 className="w-5 h-5 text-blue-400" /> Google Business Profile Integration &amp; Sync
              {googleStatus?.connected && !googleStatus.connections.some((c) => c.is_token_expired) ? (
                <span className="text-[11px] px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800">
                  CONNECTED
                </span>
              ) : (
                <span className="text-[11px] px-2 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-700">
                  ACTION NEEDED
                </span>
              )}
            </h2>
            <p className="text-xs text-slate-400">
              Authorize Google Business Profile OAuth, monitor live API quota, and trigger review ingestion &amp; reply dispatch.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => connectGoogle()}
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
            >
              {googleStatus?.connected ? "Reconnect Google OAuth" : "Connect Google OAuth"}
            </button>
            <button
              onClick={() => refreshData(true)}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold"
            >
              Probe Live API Quota
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/60 space-y-1">
            <div className="text-[11px] text-slate-400 font-semibold uppercase">Authorized Redirect URI (Google Cloud)</div>
            <div className="font-mono text-[11px] text-blue-300 break-all">
              {googleStatus?.oauth_redirect_uri ||
                "https://idm-replybot-api-50047954203.development.catalystappsail.in/api/v1/google/callback"}
            </div>
          </div>
          <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/60 space-y-1">
            <div className="text-[11px] text-slate-400 font-semibold uppercase">Pub/Sub Push Webhook Endpoint</div>
            <div className="font-mono text-[11px] text-indigo-300 break-all">
              {googleStatus?.pubsub_push_endpoint ||
                "https://idm-replybot-api-50047954203.development.catalystappsail.in/api/v1/google/pubsub?orchestrate=true"}
            </div>
          </div>
        </div>

        {googleStatus?.api_probe && !googleStatus.api_probe.ok && (
          <div className="p-3 rounded-xl border border-rose-800/70 bg-rose-950/30 text-xs text-rose-200">
            <strong>Live Google API Probe Error ({googleStatus.api_probe.error_code}):</strong>{" "}
            {googleStatus.api_probe.error_message}
          </div>
        )}

        {automationStatus?.last_google_error && (
          <div className="p-3 rounded-xl border border-amber-800/70 bg-amber-950/30 text-xs text-amber-200">
            <strong>Last Background Poller Error:</strong> {automationStatus.last_google_error}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
          <span className="text-slate-400">
            Linked Locations: <strong className="text-slate-200">{googleStatus?.locations?.length || 0}</strong> ·
            Worker Cycles: <strong className="text-slate-200">{automationStatus?.cycle_count ?? 0}</strong>
          </span>
          <div className="flex items-center gap-2">
            <button
              onClick={() => registerPubSub()}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold"
            >
              Register Pub/Sub Hook
            </button>
            <button
              onClick={() => syncLocationReviews()}
              disabled={syncingLocation || !googleStatus?.connected}
              className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50 flex items-center gap-1"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${syncingLocation ? "animate-spin" : ""}`} />
              Sync Reviews Now
            </button>
            <button
              onClick={() => runAutomationNow()}
              disabled={syncingLocation}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              Run Automation Cycle
            </button>
          </div>
        </div>
      </div>

      {/* SECTION 1: INSTANT KILL SWITCH CONTROLS */}
      <div className="p-6 rounded-2xl border border-rose-900/60 bg-gradient-to-b from-rose-950/30 to-slate-900/90 shadow-xl space-y-4">
        <div className="flex items-center gap-3">
          <div className="p-3 rounded-xl bg-rose-950 border border-rose-800 text-rose-400">
            <AlertOctagon className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              Instant Kill Switch Controls
              {globalKillSwitch ? (
                <span className="text-xs px-2 py-0.5 rounded bg-rose-600 text-white font-bold animate-pulse">
                  GLOBAL HALTED
                </span>
              ) : tenantKillSwitch ? (
                <span className="text-xs px-2 py-0.5 rounded bg-amber-500 text-slate-950 font-bold">
                  TENANT PAUSED
                </span>
              ) : (
                <span className="text-xs px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 font-bold">
                  ARMED &amp; NORMAL
                </span>
              )}
            </h2>
            <p className="text-xs text-slate-400">
              Immediate circuit breaker halting outgoing Google Business Profile reply publishing in case of PR crisis or policy breach.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
          {/* Per Tenant Kill Switch */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60 flex items-center justify-between">
            <div className="space-y-1">
              <span className="font-semibold text-slate-200 text-xs">
                Per-Tenant Kill Switch ({activeTenant.name})
              </span>
              <p className="text-[11px] text-slate-400">
                Pauses automation only for {activeTenant.name}
              </p>
            </div>
            <button
              onClick={toggleTenantKillSwitch}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                tenantKillSwitch
                  ? "bg-amber-600 hover:bg-amber-500 text-slate-950"
                  : "bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
              }`}
            >
              {tenantKillSwitch ? "RESUME AUTOMATION" : "PAUSE TENANT"}
            </button>
          </div>

          {/* Agency Wide Global Kill Switch */}
          <div className="p-4 rounded-xl border border-rose-800/80 bg-rose-950/40 flex items-center justify-between">
            <div className="space-y-1">
              <span className="font-semibold text-rose-200 text-xs flex items-center gap-1.5">
                <AlertOctagon className="w-3.5 h-3.5 text-rose-400" />
                Global Agency Kill Switch
              </span>
              <p className="text-[11px] text-rose-300/80">
                Halts publishing across all tenants simultaneously
              </p>
            </div>
            <button
              onClick={toggleGlobalKillSwitch}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                globalKillSwitch
                  ? "bg-rose-600 hover:bg-rose-500 text-white animate-pulse"
                  : "bg-rose-900 hover:bg-rose-800 text-rose-100 border border-rose-700"
              }`}
            >
              {globalKillSwitch ? "DISARM GLOBAL" : "HALT ALL"}
            </button>
          </div>
        </div>
      </div>

      {/* SECTION 2: PUBLISHING POLICY & ACTIVE HOURS */}
      <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="space-y-0.5">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Clock className="w-5 h-5 text-blue-400" /> Publishing Policy & Delivery Window
            </h2>
            <p className="text-xs text-slate-400">
              Govern which star ratings require approval and define natural operating hour jitter.
            </p>
          </div>
          <button
            onClick={handleSavePolicy}
            className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
          >
            <Save className="w-3.5 h-3.5" /> Save Policy
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 pt-1">
          {/* Policy Radio */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300">Auto-Reply Gating Mode</label>
            <select
              value={policy}
              onChange={(e) => setPolicy(e.target.value as PublishingPolicy)}
              className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-blue-500"
            >
              <option value="auto_positive_only">Auto 4-5 Stars (Hold 1-3 Stars for Human)</option>
              <option value="auto_all">Auto All Ratings (Hold Only Abusive/Safety C13-C14)</option>
              <option value="approve_all">Hold All (100% Human Sign-off Required)</option>
            </select>
          </div>

          {/* Min / Max Delay Window */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300">Delay Window (Hours Jitter)</label>
            <div className="flex items-center gap-2">
              <input
                type="number"
                min="0"
                max="12"
                value={minDelay}
                onChange={(e) => setMinDelay(parseInt(e.target.value))}
                className="w-20 text-xs px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white text-center"
              />
              <span className="text-xs text-slate-400">to</span>
              <input
                type="number"
                min="1"
                max="24"
                value={maxDelay}
                onChange={(e) => setMaxDelay(parseInt(e.target.value))}
                className="w-20 text-xs px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white text-center"
              />
              <span className="text-xs text-slate-400">hrs</span>
            </div>
          </div>

          {/* Active Operating Hours */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300">Active Publishing Hours</label>
            <div className="flex items-center gap-2">
              <input
                type="time"
                value={activeStart}
                onChange={(e) => setActiveStart(e.target.value)}
                className="text-xs px-2 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-white"
              />
              <span className="text-xs text-slate-400">-</span>
              <input
                type="time"
                value={activeEnd}
                onChange={(e) => setActiveEnd(e.target.value)}
                className="text-xs px-2 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-white"
              />
            </div>
          </div>
        </div>
      </div>

      {/* SECTION 3: VOICE PROFILE CONFIGURATION */}
      <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="space-y-0.5">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Sliders className="w-5 h-5 text-indigo-400" /> Voice & Tone Configuration
            </h2>
            <p className="text-xs text-slate-400">
              Style parameters directing Stage 2 prompt generation.
            </p>
          </div>
          <button
            onClick={handleSaveVoice}
            className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
          >
            <Save className="w-3.5 h-3.5" /> Save Voice
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {/* Formality Slider */}
          <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
            <div className="flex justify-between text-xs">
              <span className="font-semibold text-slate-300">Formality Level</span>
              <span className="font-bold text-blue-400">{formality} / 5</span>
            </div>
            <input
              type="range"
              min="1"
              max="5"
              value={formality}
              onChange={(e) => setFormality(parseInt(e.target.value))}
              className="w-full accent-blue-500 cursor-pointer"
            />
          </div>

          {/* Warmth Slider */}
          <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
            <div className="flex justify-between text-xs">
              <span className="font-semibold text-slate-300">Warmth & Empathy</span>
              <span className="font-bold text-indigo-400">{warmth} / 5</span>
            </div>
            <input
              type="range"
              min="1"
              max="5"
              value={warmth}
              onChange={(e) => setWarmth(parseInt(e.target.value))}
              className="w-full accent-indigo-500 cursor-pointer"
            />
          </div>

          {/* Emoji Policy */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300">Emoji Policy</label>
            <select
              value={emoji}
              onChange={(e) => setEmoji(e.target.value as EmojiPolicy)}
              className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
            >
              <option value="never">Never (Strict zero emojis)</option>
              <option value="minimal">Minimal (Max 1 subtle emoji on 5★ only)</option>
              <option value="encouraged">Encouraged (Conversational emojis)</option>
            </select>
          </div>

          {/* Sign off */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300">Default Sign-Off Phrase</label>
            <input
              type="text"
              value={signOff}
              onChange={(e) => setSignOff(e.target.value)}
              className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
            />
          </div>
        </div>

        {/* Special Instructions */}
        <div className="space-y-1.5 pt-1">
          <label className="text-xs font-semibold text-slate-300">Custom Brand Instructions (Prompt Appendix)</label>
          <textarea
            rows={2}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder="e.g. Always emphasize patient comfort; never provide definitive medical diagnosis in public replies..."
            className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
          />
        </div>
      </div>

      {/* SECTION 4: BANNED PHRASES MANAGEMENT */}
      <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
        <div className="space-y-0.5 border-b border-slate-800 pb-3">
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <Ban className="w-5 h-5 text-rose-400" /> Banned Phrases & Cliché Suppression
          </h2>
          <p className="text-xs text-slate-400">
            Hard constraints enforced by the Stage 3 Critic. Replies containing any active phrase will be rejected or regenerated.
          </p>
        </div>

        {/* Add new banned phrase */}
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-2 pt-1">
          <input
            type="text"
            placeholder="Prohibited phrase (e.g. As per our records)"
            value={newPhrase}
            onChange={(e) => setNewPhrase(e.target.value)}
            className="sm:col-span-2 text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
          />
          <input
            type="text"
            placeholder="Recommended replacement (optional)"
            value={replacement}
            onChange={(e) => setReplacement(e.target.value)}
            className="text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
          />
          <button
            onClick={handleAddBannedPhrase}
            className="flex items-center justify-center gap-1 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold border border-slate-700"
          >
            <Plus className="w-3.5 h-3.5" /> Add Banned Phrase
          </button>
        </div>

        {/* List of active banned phrases */}
        <div className="space-y-2 pt-2">
          {bannedPhrases.map((bp) => (
            <div
              key={bp.id}
              className={`p-3 rounded-xl border flex items-center justify-between text-xs transition-colors ${
                bp.is_active
                  ? "border-slate-800 bg-slate-950/70 text-slate-200"
                  : "border-slate-800/40 bg-slate-950/20 text-slate-500 line-through"
              }`}
            >
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-rose-300">&ldquo;{bp.phrase}&rdquo;</span>
                  {bp.category && (
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                      {bp.category}
                    </span>
                  )}
                  <span className="text-[10px] font-mono text-slate-500">[{bp.match_type}]</span>
                </div>
                {bp.replacement && (
                  <div className="text-[11px] text-emerald-400/80">
                    Replace with: &ldquo;{bp.replacement}&rdquo;
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => toggleBannedPhrase(bp.id)}
                  className={`text-[11px] px-2 py-0.5 rounded font-semibold ${
                    bp.is_active
                      ? "bg-emerald-950 text-emerald-400 border border-emerald-800"
                      : "bg-slate-800 text-slate-400"
                  }`}
                >
                  {bp.is_active ? "Enforcing" : "Disabled"}
                </button>
                <button
                  onClick={() => deleteBannedPhrase(bp.id)}
                  className="p-1 text-slate-500 hover:text-rose-400 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* SECTION 5: GROUNDED KNOWLEDGE BASE ENTRIES */}
      <div className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
        <div className="space-y-0.5 border-b border-slate-800 pb-3">
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-emerald-400" /> Grounded Knowledge Base Facts
          </h2>
          <p className="text-xs text-slate-400">
            Factual business answers (operating hours, parking, insurance, direct URLs) retrieved via RAG into Stage 2 prompts.
          </p>
        </div>

        {/* Add KB Entry form */}
        <div className="space-y-2 p-3.5 rounded-xl border border-slate-800 bg-slate-950/40">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <input
              type="text"
              placeholder="Title (e.g. Parking Validation Policy)"
              value={kbTitle}
              onChange={(e) => setKbTitle(e.target.value)}
              className="text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
            />
            <select
              value={kbCategory}
              onChange={(e) => setKbCategory(e.target.value)}
              className="text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
            >
              <option value="general">General</option>
              <option value="hours">Hours &amp; Days</option>
              <option value="pricing">Pricing &amp; Insurance</option>
              <option value="contact">Contact &amp; Emergency</option>
              <option value="services">Services &amp; Booking</option>
              <option value="faq">FAQ</option>
            </select>
            <button
              onClick={handleAddKB}
              className="flex items-center justify-center gap-1 px-3 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
            >
              <Plus className="w-3.5 h-3.5" /> Add Knowledge Fact
            </button>
          </div>
          <textarea
            rows={2}
            placeholder="Fact details or policy text injected when relevant questions are asked..."
            value={kbContent}
            onChange={(e) => setKbContent(e.target.value)}
            className="w-full text-xs px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white focus:outline-none"
          />
        </div>

        {/* List of KB items */}
        <div className="space-y-2.5 pt-1">
          {knowledgeEntries.map((kb) => (
            <div
              key={kb.id}
              className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 flex items-start justify-between gap-3 text-xs"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-100">{kb.title}</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-950 text-blue-300 border border-blue-900 uppercase font-mono">
                    {kb.category}
                  </span>
                </div>
                <p className="text-slate-300 leading-relaxed text-[11px]">{kb.content}</p>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  onClick={() => toggleKnowledgeEntry(kb.id)}
                  className={`text-[10px] px-2 py-0.5 rounded font-semibold ${
                    kb.is_active
                      ? "bg-emerald-950 text-emerald-400 border border-emerald-800"
                      : "bg-slate-800 text-slate-500"
                  }`}
                >
                  {kb.is_active ? "Active" : "Disabled"}
                </button>
                <button
                  onClick={() => deleteKnowledgeEntry(kb.id)}
                  className="p-1 text-slate-500 hover:text-rose-400"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
