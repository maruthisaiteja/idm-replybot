"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import {
  Tenant,
  TenantSettings,
  Review,
  VoiceProfile,
  BannedPhrase,
  KnowledgeBaseEntry,
  AuditEvent,
  AnalyticsMetrics,
} from "../types";
import {
  MOCK_TENANTS,
  MOCK_REVIEWS,
  MOCK_VOICE_PROFILES,
  MOCK_BANNED_PHRASES,
  MOCK_KNOWLEDGE_ENTRIES,
  MOCK_AUDIT_LOGS,
  getAnalyticsData,
  getGlobalKillSwitch,
  setGlobalKillSwitch,
  getTenantKillSwitch,
  setTenantKillSwitch,
  fetchTenantsApi,
  fetchReviewsApi,
  fetchVoiceProfileApi,
  saveVoiceProfileApi,
  fetchBannedPhrasesApi,
  createBannedPhraseApi,
  toggleBannedPhraseApi,
  deleteBannedPhraseApi,
  fetchKnowledgeBaseApi,
  createKnowledgeEntryApi,
  toggleKnowledgeEntryApi,
  deleteKnowledgeEntryApi,
  savePublishingPolicyApi,
  approveReviewApi,
  editReviewReplyApi,
  skipReviewApi,
  regenerateReviewApi,
  publishReplyNowApi,
  fetchKillSwitchApi,
  setKillSwitchApi,
  fetchAnalyticsApi,
  fetchAuditLogsApi,
  fetchGoogleStatusApi,
  fetchGoogleAuthUrlApi,
  registerPubSubApi,
  triggerLocationSyncApi,
  fetchAutomationStatusApi,
  triggerAutomationRunApi,
  GoogleIntegrationStatus,
  AutomationStatus,
} from "../lib/api";

interface ToastMessage {
  id: string;
  type: "success" | "error" | "info" | "warning";
  message: string;
}

interface TenantContextType {
  activeTenant: Tenant;
  tenants: Tenant[];
  switchTenant: (tenantId: string) => void;
  globalKillSwitch: boolean;
  tenantKillSwitch: boolean;
  toggleGlobalKillSwitch: () => void;
  toggleTenantKillSwitch: () => void;
  reviews: Review[];
  holdReviews: Review[];
  scheduledReviews: Review[];
  holdCount: number;
  scheduledCount: number;
  voiceProfile: VoiceProfile;
  updateVoiceProfile: (updated: Partial<VoiceProfile>) => void;
  bannedPhrases: BannedPhrase[];
  addBannedPhrase: (phrase: string, matchType?: "exact" | "contains" | "regex", replacement?: string) => void;
  toggleBannedPhrase: (id: string) => void;
  deleteBannedPhrase: (id: string) => void;
  knowledgeEntries: KnowledgeBaseEntry[];
  addKnowledgeEntry: (entry: Omit<KnowledgeBaseEntry, "id" | "tenant_id">) => void;
  toggleKnowledgeEntry: (id: string) => void;
  deleteKnowledgeEntry: (id: string) => void;
  auditLogs: AuditEvent[];
  analyticsData: AnalyticsMetrics;
  googleStatus: GoogleIntegrationStatus | null;
  automationStatus: AutomationStatus | null;
  loadingData: boolean;
  syncingLocation: boolean;
  refreshData: (probeGoogle?: boolean) => Promise<void>;
  connectGoogle: () => Promise<void>;
  syncLocationReviews: (locationId?: string) => Promise<void>;
  runAutomationNow: () => Promise<void>;
  registerPubSub: () => Promise<void>;
  approveReview: (reviewId: string, immediate?: boolean) => void;
  skipReview: (reviewId: string) => void;
  regenerateReply: (reviewId: string) => void;
  updateDraftReply: (reviewId: string, text: string, immediate?: boolean) => void;
  publishScheduledNow: (reviewId: string) => void;
  updatePublishingPolicy: (
    policy: "auto_all" | "auto_positive_only" | "approve_all",
    overrides?: Partial<TenantSettings>
  ) => void;
  toasts: ToastMessage[];
  addToast: (message: string, type?: "success" | "error" | "info" | "warning") => void;
  dismissToast: (id: string) => void;
}

const TenantContext = createContext<TenantContextType | undefined>(undefined);

export function TenantProvider({ children }: { children: React.ReactNode }) {
  const [tenants, setTenants] = useState<Tenant[]>(MOCK_TENANTS);
  const [activeTenantId, setActiveTenantId] = useState<string>(MOCK_TENANTS[0].id);
  const [reviews, setReviews] = useState<Review[]>(MOCK_REVIEWS);
  const [globalKill, setGlobalKill] = useState<boolean>(getGlobalKillSwitch());
  const [tenantKill, setTenantKill] = useState<boolean>(getTenantKillSwitch(activeTenantId));
  const [voiceProfiles, setVoiceProfiles] = useState(MOCK_VOICE_PROFILES);
  const [bannedPhrasesMap, setBannedPhrasesMap] = useState(MOCK_BANNED_PHRASES);
  const [knowledgeMap, setKnowledgeMap] = useState(MOCK_KNOWLEDGE_ENTRIES);
  const [auditLogs, setAuditLogs] = useState<AuditEvent[]>(MOCK_AUDIT_LOGS);
  const [analyticsData, setAnalyticsData] = useState<AnalyticsMetrics>(() =>
    getAnalyticsData(MOCK_TENANTS[0].id)
  );
  const [googleStatus, setGoogleStatus] = useState<GoogleIntegrationStatus | null>(null);
  const [automationStatus, setAutomationStatus] = useState<AutomationStatus | null>(null);
  const [loadingData, setLoadingData] = useState<boolean>(false);
  const [syncingLocation, setSyncingLocation] = useState<boolean>(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const activeTenant = tenants.find((t) => t.id === activeTenantId) || tenants[0];

  const addToast = useCallback(
    (message: string, type: "success" | "error" | "info" | "warning" = "success") => {
      const id = Math.random().toString(36).substring(2, 9);
      setToasts((prev) => [...prev, { id, message, type }]);
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4500);
    },
    []
  );

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const refreshData = useCallback(
    async (probeGoogle = false) => {
      setLoadingData(true);
      try {
        const fetchedTenants = await fetchTenantsApi().catch(() => null);
        const resolvedTenantId =
          fetchedTenants && fetchedTenants.length > 0
            ? fetchedTenants.some((t) => t.id === activeTenantId)
              ? activeTenantId
              : fetchedTenants[0].id
            : activeTenantId;
        const resolvedTenantName =
          fetchedTenants?.find((t) => t.id === resolvedTenantId)?.name || "IDM Smart Tech";

        if (fetchedTenants && fetchedTenants.length > 0) {
          setTenants(fetchedTenants);
          if (resolvedTenantId !== activeTenantId) {
            setActiveTenantId(resolvedTenantId);
          }
        }

        const [
          liveReviews,
          liveVoice,
          liveBanned,
          liveKb,
          liveKill,
          liveAnalytics,
          liveAudit,
          liveGoogle,
          liveAuto,
        ] = await Promise.allSettled([
          fetchReviewsApi(resolvedTenantId),
          fetchVoiceProfileApi(resolvedTenantId, resolvedTenantName),
          fetchBannedPhrasesApi(resolvedTenantId),
          fetchKnowledgeBaseApi(resolvedTenantId),
          fetchKillSwitchApi(),
          fetchAnalyticsApi(resolvedTenantId),
          fetchAuditLogsApi(resolvedTenantId),
          fetchGoogleStatusApi(resolvedTenantId, probeGoogle),
          fetchAutomationStatusApi(),
        ]);

        if (liveReviews.status === "fulfilled") {
          setReviews(liveReviews.value);
        }
        if (liveVoice.status === "fulfilled") {
          setVoiceProfiles((prev) => ({ ...prev, [resolvedTenantId]: liveVoice.value }));
        }
        if (liveBanned.status === "fulfilled") {
          setBannedPhrasesMap((prev) => ({ ...prev, [resolvedTenantId]: liveBanned.value }));
        }
        if (liveKb.status === "fulfilled") {
          setKnowledgeMap((prev) => ({ ...prev, [resolvedTenantId]: liveKb.value }));
        }
        if (liveKill.status === "fulfilled") {
          const ks = liveKill.value;
          setGlobalKill(Boolean(ks.global_halt));
          setGlobalKillSwitch(Boolean(ks.global_halt));
          const tHalt = Boolean(ks.tenant_halts?.[resolvedTenantId]);
          setTenantKill(tHalt);
          setTenantKillSwitch(resolvedTenantId, tHalt);
        }
        if (liveAnalytics.status === "fulfilled") {
          setAnalyticsData(liveAnalytics.value);
        }
        if (liveAudit.status === "fulfilled") {
          setAuditLogs(liveAudit.value);
        }
        if (liveGoogle.status === "fulfilled") {
          setGoogleStatus(liveGoogle.value);
        }
        if (liveAuto.status === "fulfilled") {
          setAutomationStatus(liveAuto.value);
        }
      } finally {
        setLoadingData(false);
      }
    },
    [activeTenantId]
  );

  useEffect(() => {
    refreshData(false);
  }, [refreshData]);

  const switchTenant = (tenantId: string) => {
    const selected = tenants.find((t) => t.id === tenantId);
    if (selected) {
      setActiveTenantId(tenantId);
      addToast(`Switched active tenant to ${selected.name}`, "info");
    }
  };

  const toggleGlobalKillSwitch = async () => {
    const nextVal = !globalKill;
    setGlobalKill(nextVal);
    setGlobalKillSwitch(nextVal);
    try {
      await setKillSwitchApi("global", nextVal);
      await refreshData(false);
      if (nextVal) {
        addToast("EMERGENCY KILL SWITCH ACTIVATED: All automated replies paused across ALL tenants!", "error");
      } else {
        addToast("Global Kill Switch deactivated: Automated publishing resumed.", "success");
      }
    } catch (err: any) {
      setGlobalKill(!nextVal);
      setGlobalKillSwitch(!nextVal);
      addToast(`Failed to update global kill switch: ${err?.message || "API error"}`, "error");
    }
  };

  const toggleTenantKillSwitch = async () => {
    const nextVal = !tenantKill;
    setTenantKill(nextVal);
    setTenantKillSwitch(activeTenantId, nextVal);
    try {
      await setKillSwitchApi("tenant", nextVal, activeTenantId);
      await refreshData(false);
      if (nextVal) {
        addToast(`Kill switch activated for ${activeTenant.name}: Automated replies paused.`, "warning");
      } else {
        addToast(`Kill switch deactivated for ${activeTenant.name}: Pipeline resumed.`, "success");
      }
    } catch (err: any) {
      setTenantKill(!nextVal);
      setTenantKillSwitch(activeTenantId, !nextVal);
      addToast(`Failed to update tenant kill switch: ${err?.message || "API error"}`, "error");
    }
  };

  const currentVoiceProfile = voiceProfiles[activeTenantId] || {
    id: `vp-${activeTenantId}`,
    tenant_id: activeTenantId,
    name: `${activeTenant.name} Voice Profile`,
    tone: "warm, authentic, professional",
    formality_level: 3,
    warmth_level: 4,
    emoji_policy: "minimal",
    reply_length_preference: "moderate",
    sign_off_phrase: `Warm regards, The ${activeTenant.name} Team`,
    keywords_to_include: [activeTenant.name, "community"],
    keywords_to_avoid: ["sorry for the inconvenience"],
    staff_names: ["Team"],
    is_active: true,
  };

  const updateVoiceProfile = async (updated: Partial<VoiceProfile>) => {
    const merged = { ...currentVoiceProfile, ...updated };
    setVoiceProfiles((prev) => ({
      ...prev,
      [activeTenantId]: merged,
    }));
    try {
      const saved = await saveVoiceProfileApi(activeTenantId, merged);
      setVoiceProfiles((prev) => ({ ...prev, [activeTenantId]: saved }));
      addToast("Voice profile configuration saved to database", "success");
    } catch (err: any) {
      addToast(`Voice saved locally; backend sync warning: ${err?.message || "API error"}`, "warning");
    }
  };

  const bannedPhrases = bannedPhrasesMap[activeTenantId] || [];

  const addBannedPhrase = async (
    phrase: string,
    matchType: "exact" | "contains" | "regex" = "contains",
    replacement?: string
  ) => {
    try {
      const created = await createBannedPhraseApi(activeTenantId, {
        phrase,
        match_type: matchType,
        replacement,
      });
      setBannedPhrasesMap((prev) => ({
        ...prev,
        [activeTenantId]: [...(prev[activeTenantId] || []), created],
      }));
      addToast(`Added banned phrase: "${phrase}"`, "success");
    } catch (err: any) {
      addToast(`Failed to add banned phrase: ${err?.message || "API error"}`, "error");
    }
  };

  const toggleBannedPhrase = async (id: string) => {
    try {
      const updated = await toggleBannedPhraseApi(activeTenantId, id);
      setBannedPhrasesMap((prev) => ({
        ...prev,
        [activeTenantId]: (prev[activeTenantId] || []).map((bp) => (bp.id === id ? updated : bp)),
      }));
    } catch (err: any) {
      addToast(`Failed to toggle banned phrase: ${err?.message || "API error"}`, "error");
    }
  };

  const deleteBannedPhrase = async (id: string) => {
    try {
      await deleteBannedPhraseApi(activeTenantId, id);
      setBannedPhrasesMap((prev) => ({
        ...prev,
        [activeTenantId]: (prev[activeTenantId] || []).filter((bp) => bp.id !== id),
      }));
      addToast("Banned phrase removed", "info");
    } catch (err: any) {
      addToast(`Failed to remove banned phrase: ${err?.message || "API error"}`, "error");
    }
  };

  const knowledgeEntries = knowledgeMap[activeTenantId] || [];

  const addKnowledgeEntry = async (entry: Omit<KnowledgeBaseEntry, "id" | "tenant_id">) => {
    try {
      const created = await createKnowledgeEntryApi(activeTenantId, {
        title: entry.title,
        content: entry.content,
        category: entry.category,
      });
      setKnowledgeMap((prev) => ({
        ...prev,
        [activeTenantId]: [...(prev[activeTenantId] || []), created],
      }));
      addToast(`Added knowledge base item: "${entry.title}"`, "success");
    } catch (err: any) {
      addToast(`Failed to add KB item: ${err?.message || "API error"}`, "error");
    }
  };

  const toggleKnowledgeEntry = async (id: string) => {
    try {
      const updated = await toggleKnowledgeEntryApi(activeTenantId, id);
      setKnowledgeMap((prev) => ({
        ...prev,
        [activeTenantId]: (prev[activeTenantId] || []).map((k) => (k.id === id ? updated : k)),
      }));
    } catch (err: any) {
      addToast(`Failed to toggle KB item: ${err?.message || "API error"}`, "error");
    }
  };

  const deleteKnowledgeEntry = async (id: string) => {
    try {
      await deleteKnowledgeEntryApi(activeTenantId, id);
      setKnowledgeMap((prev) => ({
        ...prev,
        [activeTenantId]: (prev[activeTenantId] || []).filter((k) => k.id !== id),
      }));
      addToast("Knowledge base entry deleted", "info");
    } catch (err: any) {
      addToast(`Failed to delete KB item: ${err?.message || "API error"}`, "error");
    }
  };

  const approveReview = async (reviewId: string, immediate: boolean = false) => {
    const rev = reviews.find((r) => r.id === reviewId);
    if (!rev?.reply?.id) {
      addToast("No reply candidate found yet for this review.", "warning");
      return;
    }
    try {
      await approveReviewApi(rev.reply.id, immediate);
      await refreshData(false);
      addToast(
        immediate ? "Review reply published immediately to Google Business Profile!" : "Review reply approved and scheduled.",
        "success"
      );
    } catch (err: any) {
      addToast(`Approve/publish failed: ${err?.message || "API error"}`, "error");
    }
  };

  const skipReview = async (reviewId: string) => {
    const rev = reviews.find((r) => r.id === reviewId);
    if (!rev?.reply?.id) {
      addToast("No pending reply found to skip.", "warning");
      return;
    }
    try {
      await skipReviewApi(rev.reply.id);
      await refreshData(false);
      addToast("Review dismissed from queue without public reply", "info");
    } catch (err: any) {
      addToast(`Skip failed: ${err?.message || "API error"}`, "error");
    }
  };

  const regenerateReply = async (reviewId: string) => {
    try {
      await regenerateReviewApi(reviewId);
      await refreshData(false);
      addToast("Regenerated fresh AI reply candidate using Gemini 2.5 Flash", "success");
    } catch (err: any) {
      addToast(`Regeneration failed: ${err?.message || "API error"}`, "error");
    }
  };

  const updateDraftReply = async (reviewId: string, text: string, immediate: boolean = false) => {
    const rev = reviews.find((r) => r.id === reviewId);
    if (!rev?.reply?.id) {
      addToast("No reply record exists yet for this review.", "warning");
      return;
    }
    try {
      await editReviewReplyApi(rev.reply.id, text, immediate);
      await refreshData(false);
      addToast(immediate ? "Edited reply saved and published to GBP!" : "Draft reply updated", "success");
    } catch (err: any) {
      addToast(`Failed to save edited reply: ${err?.message || "API error"}`, "error");
    }
  };

  const publishScheduledNow = async (reviewId: string) => {
    const rev = reviews.find((r) => r.id === reviewId);
    if (!rev?.reply?.id) {
      addToast("No scheduled reply found for this review.", "warning");
      return;
    }
    try {
      await publishReplyNowApi(rev.reply.id);
      await refreshData(false);
      addToast("Scheduled reply dispatched to Google Business Profile!", "success");
    } catch (err: any) {
      addToast(`Publish failed: ${err?.message || "API error"}`, "error");
    }
  };

  const updatePublishingPolicy = async (
    policy: "auto_all" | "auto_positive_only" | "approve_all",
    overrides?: Partial<TenantSettings>
  ) => {
    const nextSettings: TenantSettings = {
      ...activeTenant.settings,
      ...(overrides || {}),
      publishing_policy: policy,
    };
    const parseHour = (hhmm: string | number, fallback: number): number => {
      if (typeof hhmm === "number") return hhmm;
      const parsed = parseInt(String(hhmm).split(":")[0], 10);
      return Number.isFinite(parsed) ? Math.max(0, Math.min(23, parsed)) : fallback;
    };
    try {
      await savePublishingPolicyApi(activeTenantId, {
        mode: policy,
        min_delay_hours: Number(nextSettings.delay_window_hours_min ?? 1),
        max_delay_hours: Number(nextSettings.delay_window_hours_max ?? 3),
        active_hours_start: parseHour(nextSettings.active_hours_start, 8),
        active_hours_end: parseHour(nextSettings.active_hours_end, 21),
        daily_reply_cap: Number(nextSettings.daily_reply_cap ?? 50),
        burst_limit: Number(nextSettings.burst_limit_10min ?? 5),
      });
      await refreshData(false);
      addToast(`Publishing policy & schedule saved ("${policy}")`, "success");
    } catch (err: any) {
      addToast(`Failed to save publishing policy: ${err?.message || "API error"}`, "error");
    }
  };

  const connectGoogle = async () => {
    try {
      const res = await fetchGoogleAuthUrlApi(activeTenantId);
      if (res.authorization_url) {
        window.location.href = res.authorization_url;
        return;
      }
      addToast("Google OAuth authorization URL missing from backend response.", "error");
    } catch (err: any) {
      addToast(`Could not start Google OAuth: ${err?.message || "API error"}`, "error");
    }
  };

  const syncLocationReviews = async (locationId?: string) => {
    const targetLoc =
      locationId ||
      googleStatus?.locations?.find((l) => l.is_active)?.id ||
      googleStatus?.locations?.[0]?.id;
    if (!targetLoc) {
      addToast("No Google Business Profile location linked yet. Connect Google first.", "warning");
      return;
    }
    setSyncingLocation(true);
    try {
      const res = await triggerLocationSyncApi(targetLoc, true);
      await refreshData(true);
      addToast(
        `Sync complete: ${res.ingested || 0} new review(s), ${res.orchestrated || 0} AI reply queued.`,
        "success"
      );
    } catch (err: any) {
      await refreshData(true);
      addToast(`Google sync blocked: ${err?.message || "Check Google OAuth / API quota"}`, "error");
    } finally {
      setSyncingLocation(false);
    }
  };

  const runAutomationNow = async () => {
    setSyncingLocation(true);
    try {
      await triggerAutomationRunApi();
      await refreshData(false);
      addToast("Background automation cycle executed (poll + AI triage + due publish scan).", "info");
    } catch (err: any) {
      addToast(`Automation run error: ${err?.message || "API error"}`, "error");
    } finally {
      setSyncingLocation(false);
    }
  };

  const registerPubSub = async () => {
    try {
      await registerPubSubApi(activeTenantId);
      await refreshData(true);
      addToast("Google Business Profile Pub/Sub notification hook registered!", "success");
    } catch (err: any) {
      addToast(`Pub/Sub registration failed: ${err?.message || "API error"}`, "error");
    }
  };

  // Filter reviews for active tenant
  const tenantReviews = reviews.filter((r) => r.tenant_id === activeTenantId);
  const holdReviews = tenantReviews.filter(
    (r) => r.status === "held" || r.classification?.requires_human_review
  );
  const scheduledReviews = tenantReviews.filter((r) => r.status === "scheduled");

  return (
    <TenantContext.Provider
      value={{
        activeTenant,
        tenants,
        switchTenant,
        globalKillSwitch: globalKill,
        tenantKillSwitch: tenantKill,
        toggleGlobalKillSwitch,
        toggleTenantKillSwitch,
        reviews: tenantReviews,
        holdReviews,
        scheduledReviews,
        holdCount: holdReviews.length,
        scheduledCount: scheduledReviews.length,
        voiceProfile: currentVoiceProfile,
        updateVoiceProfile,
        bannedPhrases,
        addBannedPhrase,
        toggleBannedPhrase,
        deleteBannedPhrase,
        knowledgeEntries,
        addKnowledgeEntry,
        toggleKnowledgeEntry,
        deleteKnowledgeEntry,
        auditLogs,
        analyticsData,
        googleStatus,
        automationStatus,
        loadingData,
        syncingLocation,
        refreshData,
        connectGoogle,
        syncLocationReviews,
        runAutomationNow,
        registerPubSub,
        approveReview,
        skipReview,
        regenerateReply,
        updateDraftReply,
        publishScheduledNow,
        updatePublishingPolicy,
        toasts,
        addToast,
        dismissToast,
      }}
    >
      {children}
    </TenantContext.Provider>
  );
}

export function useTenant() {
  const context = useContext(TenantContext);
  if (!context) {
    throw new Error("useTenant must be used within a TenantProvider");
  }
  return context;
}
