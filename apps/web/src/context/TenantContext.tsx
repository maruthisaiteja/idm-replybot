"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import {
  Tenant,
  Review,
  VoiceProfile,
  BannedPhrase,
  KnowledgeBaseEntry,
  AuditEvent,
} from "../types";
import {
  MOCK_TENANTS,
  MOCK_REVIEWS,
  MOCK_VOICE_PROFILES,
  MOCK_BANNED_PHRASES,
  MOCK_KNOWLEDGE_ENTRIES,
  MOCK_AUDIT_LOGS,
  getGlobalKillSwitch,
  setGlobalKillSwitch,
  getTenantKillSwitch,
  setTenantKillSwitch,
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
  approveReview: (reviewId: string, immediate?: boolean) => void;
  skipReview: (reviewId: string) => void;
  regenerateReply: (reviewId: string) => void;
  updateDraftReply: (reviewId: string, text: string) => void;
  publishScheduledNow: (reviewId: string) => void;
  updatePublishingPolicy: (policy: "auto_all" | "auto_positive_only" | "approve_all") => void;
  toasts: ToastMessage[];
  addToast: (message: string, type?: "success" | "error" | "info" | "warning") => void;
  dismissToast: (id: string) => void;
}

const TenantContext = createContext<TenantContextType | undefined>(undefined);

export function TenantProvider({ children }: { children: React.ReactNode }) {
  const [tenants] = useState<Tenant[]>(MOCK_TENANTS);
  const [activeTenantId, setActiveTenantId] = useState<string>(MOCK_TENANTS[0].id);
  const [reviews, setReviews] = useState<Review[]>(MOCK_REVIEWS);
  const [globalKill, setGlobalKill] = useState<boolean>(getGlobalKillSwitch());
  const [tenantKill, setTenantKill] = useState<boolean>(getTenantKillSwitch(activeTenantId));
  const [voiceProfiles, setVoiceProfiles] = useState(MOCK_VOICE_PROFILES);
  const [bannedPhrasesMap, setBannedPhrasesMap] = useState(MOCK_BANNED_PHRASES);
  const [knowledgeMap, setKnowledgeMap] = useState(MOCK_KNOWLEDGE_ENTRIES);
  const [auditLogs, setAuditLogs] = useState<AuditEvent[]>(MOCK_AUDIT_LOGS);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const activeTenant = tenants.find((t) => t.id === activeTenantId) || tenants[0];

  useEffect(() => {
    setTenantKill(getTenantKillSwitch(activeTenantId));
  }, [activeTenantId]);

  const addToast = (
    message: string,
    type: "success" | "error" | "info" | "warning" = "success"
  ) => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  };

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const switchTenant = (tenantId: string) => {
    const selected = tenants.find((t) => t.id === tenantId);
    if (selected) {
      setActiveTenantId(tenantId);
      addToast(`Switched active tenant to ${selected.name}`, "info");
    }
  };

  const toggleGlobalKillSwitch = () => {
    const nextVal = !globalKill;
    setGlobalKill(nextVal);
    setGlobalKillSwitch(nextVal);

    const event: AuditEvent = {
      id: `aud-${Date.now()}`,
      tenant_name: "GLOBAL / ALL TENANTS",
      actor: "marut@agency.io",
      actor_type: "agency_admin",
      action: nextVal ? "global_kill_switch_ACTIVATED" : "global_kill_switch_DEACTIVATED",
      entity_type: "system_policy",
      entity_id: "global",
      details: {
        active: nextVal,
        message: nextVal
          ? "HALTED all automated publishing across all tenant GBP pipelines"
          : "Resumed normal automated review publishing workflow",
      },
      timestamp: new Date().toISOString(),
      ip_address: "192.168.1.45",
    };
    setAuditLogs((prev) => [event, ...prev]);

    if (nextVal) {
      addToast("EMERGENCY KILL SWITCH ACTIVATED: All automated replies paused across ALL tenants!", "error");
    } else {
      addToast("Global Kill Switch deactivated: Automated publishing resumed.", "success");
    }
  };

  const toggleTenantKillSwitch = () => {
    const nextVal = !tenantKill;
    setTenantKill(nextVal);
    setTenantKillSwitch(activeTenantId, nextVal);

    const event: AuditEvent = {
      id: `aud-${Date.now()}`,
      tenant_id: activeTenantId,
      tenant_name: activeTenant.name,
      actor: "marut@agency.io",
      actor_type: "agency_admin",
      action: nextVal ? "tenant_kill_switch_ACTIVATED" : "tenant_kill_switch_DEACTIVATED",
      entity_type: "tenant_settings",
      entity_id: activeTenantId,
      details: {
        tenant_name: activeTenant.name,
        active: nextVal,
      },
      timestamp: new Date().toISOString(),
      ip_address: "192.168.1.45",
    };
    setAuditLogs((prev) => [event, ...prev]);

    if (nextVal) {
      addToast(`Kill switch activated for ${activeTenant.name}: Automated replies paused.`, "warning");
    } else {
      addToast(`Kill switch deactivated for ${activeTenant.name}: Pipeline resumed.`, "success");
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

  const updateVoiceProfile = (updated: Partial<VoiceProfile>) => {
    setVoiceProfiles((prev) => ({
      ...prev,
      [activeTenantId]: {
        ...currentVoiceProfile,
        ...updated,
      },
    }));
    addToast("Voice profile configuration updated successfully", "success");
  };

  const bannedPhrases = bannedPhrasesMap[activeTenantId] || [];

  const addBannedPhrase = (
    phrase: string,
    matchType: "exact" | "contains" | "regex" = "contains",
    replacement?: string
  ) => {
    const newEntry: BannedPhrase = {
      id: `bp-${Date.now()}`,
      tenant_id: activeTenantId,
      phrase,
      match_type: matchType,
      replacement,
      is_active: true,
    };
    setBannedPhrasesMap((prev) => ({
      ...prev,
      [activeTenantId]: [...(prev[activeTenantId] || []), newEntry],
    }));
    addToast(`Added banned phrase: "${phrase}"`, "success");
  };

  const toggleBannedPhrase = (id: string) => {
    setBannedPhrasesMap((prev) => ({
      ...prev,
      [activeTenantId]: (prev[activeTenantId] || []).map((bp) =>
        bp.id === id ? { ...bp, is_active: !bp.is_active } : bp
      ),
    }));
  };

  const deleteBannedPhrase = (id: string) => {
    setBannedPhrasesMap((prev) => ({
      ...prev,
      [activeTenantId]: (prev[activeTenantId] || []).map((bp) => bp).filter((bp) => bp.id !== id),
    }));
    addToast("Banned phrase removed", "info");
  };

  const knowledgeEntries = knowledgeMap[activeTenantId] || [];

  const addKnowledgeEntry = (entry: Omit<KnowledgeBaseEntry, "id" | "tenant_id">) => {
    const newEntry: KnowledgeBaseEntry = {
      id: `kb-${Date.now()}`,
      tenant_id: activeTenantId,
      ...entry,
    };
    setKnowledgeMap((prev) => ({
      ...prev,
      [activeTenantId]: [...(prev[activeTenantId] || []), newEntry],
    }));
    addToast(`Added knowledge base item: "${entry.title}"`, "success");
  };

  const toggleKnowledgeEntry = (id: string) => {
    setKnowledgeMap((prev) => ({
      ...prev,
      [activeTenantId]: (prev[activeTenantId] || []).map((k) =>
        k.id === id ? { ...k, is_active: !k.is_active } : k
      ),
    }));
  };

  const deleteKnowledgeEntry = (id: string) => {
    setKnowledgeMap((prev) => ({
      ...prev,
      [activeTenantId]: (prev[activeTenantId] || []).filter((k) => k.id !== id),
    }));
    addToast("Knowledge base entry deleted", "info");
  };

  const approveReview = (reviewId: string, immediate: boolean = false) => {
    setReviews((prev) =>
      prev.map((r) => {
        if (r.id === reviewId) {
          const nextStatus = immediate ? "published" : "scheduled";
          return {
            ...r,
            status: nextStatus,
            reply: r.reply
              ? {
                  ...r.reply,
                  status: nextStatus,
                  published_at: immediate ? new Date().toISOString() : undefined,
                  scheduled_publish_at: immediate
                    ? undefined
                    : new Date(Date.now() + 3600000 * 2).toISOString(),
                  author_type: "human",
                }
              : undefined,
          };
        }
        return r;
      })
    );

    const event: AuditEvent = {
      id: `aud-${Date.now()}`,
      tenant_id: activeTenantId,
      tenant_name: activeTenant.name,
      actor: "marut@agency.io",
      actor_type: "agency_admin",
      action: immediate ? "review_approved_published_immediate" : "review_approved_scheduled",
      entity_type: "review",
      entity_id: reviewId,
      details: { immediate },
      timestamp: new Date().toISOString(),
    };
    setAuditLogs((prev) => [event, ...prev]);

    addToast(
      immediate ? "Review reply published immediately to GBP!" : "Review reply approved and scheduled.",
      "success"
    );
  };

  const skipReview = (reviewId: string) => {
    setReviews((prev) =>
      prev.map((r) => {
        if (r.id === reviewId) {
          return {
            ...r,
            status: "already_replied",
            reply: r.reply ? { ...r.reply, status: "skipped" } : undefined,
          };
        }
        return r;
      })
    );
    addToast("Review dismissed from queue without public reply", "info");
  };

  const regenerateReply = (reviewId: string) => {
    const variations = [
      "Thank you for sharing your thoughtful experience! We are committed to providing smooth, attentive care every single day.",
      "We truly value your candid feedback. Our team is discussing this directly to ensure future visits exceed your expectations.",
      "Thank you for stopping by and taking the time to let us know how we did. We hope to see you again soon!",
    ];
    const randomReply = variations[Math.floor(Math.random() * variations.length)];

    setReviews((prev) =>
      prev.map((r) => {
        if (r.id === reviewId) {
          return {
            ...r,
            reply: r.reply
              ? {
                  ...r.reply,
                  text: randomReply,
                  created_at: new Date().toISOString(),
                  similarity_score: 0.14,
                  critic_score: { human_likeness: 9.7, specificity: 9.3, safety: 10.0 },
                }
              : undefined,
          };
        }
        return r;
      })
    );
    addToast("Generated fresh AI reply candidate with high human-likeness score", "success");
  };

  const updateDraftReply = (reviewId: string, text: string) => {
    setReviews((prev) =>
      prev.map((r) => {
        if (r.id === reviewId) {
          return {
            ...r,
            reply: r.reply
              ? {
                  ...r.reply,
                  text,
                  author_type: "human",
                }
              : {
                  id: `rep-${Date.now()}`,
                  review_id: reviewId,
                  text,
                  status: "draft",
                  author_type: "human",
                  created_at: new Date().toISOString(),
                },
          };
        }
        return r;
      })
    );
    addToast("Draft reply updated", "success");
  };

  const publishScheduledNow = (reviewId: string) => {
    setReviews((prev) =>
      prev.map((r) => {
        if (r.id === reviewId) {
          return {
            ...r,
            status: "published",
            reply: r.reply
              ? {
                  ...r.reply,
                  status: "published",
                  published_at: new Date().toISOString(),
                  scheduled_publish_at: undefined,
                }
              : undefined,
          };
        }
        return r;
      })
    );
    addToast("Scheduled reply dispatched immediately to Google Business Profile", "success");
  };

  const updatePublishingPolicy = (policy: "auto_all" | "auto_positive_only" | "approve_all") => {
    activeTenant.settings.publishing_policy = policy;
    addToast(`Publishing policy set to "${policy}"`, "success");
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
