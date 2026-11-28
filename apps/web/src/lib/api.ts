import {
  Tenant,
  Location,
  Review,
  VoiceProfile,
  BannedPhrase,
  KnowledgeBaseEntry,
  AuditEvent,
  ColdStartSample,
  AnalyticsMetrics,
  CaseCode,
} from "../types/index";

export const MOCK_TENANTS: Tenant[] = [
  {
    id: "30000000-0000-0000-0000-000000000001",
    agency_id: "10000000-0000-0000-0000-000000000001",
    name: "IDM Smart Tech",
    slug: "idm-smart-tech",
    industry: "Digital Marketing, Web & App Development, Tech Solutions",
    timezone: "Asia/Kolkata",
    website: "https://idmsmarttech.com",
    is_active: true,
    settings: {
      auto_reply_enabled: true,
      publishing_policy: "auto_all",
      min_star_auto_reply: 1,
      human_gating_threshold: 1,
      delay_window_hours_min: 1,
      delay_window_hours_max: 3,
      active_hours_start: "08:30",
      active_hours_end: "21:00",
      daily_reply_cap: 50,
      burst_limit_10min: 5,
      kill_switch_active: false,
    },
  },
];

export const MOCK_LOCATIONS: Location[] = [
  {
    id: "loc-idm-1",
    tenant_id: "30000000-0000-0000-0000-000000000001",
    name: "IDM Smart Tech - Google Verified Listing",
    store_code: "IDM-HQ-01",
    address: "Google Maps Verified Business Location",
    phone_number: "+91 40 4455 6677",
    timezone: "Asia/Kolkata",
    is_active: true,
    review_count: 0,
    average_rating: 5.0,
  },
];

export const MOCK_REVIEWS: Review[] = [];

export const MOCK_VOICE_PROFILES: Record<string, VoiceProfile> = {
  "30000000-0000-0000-0000-000000000001": {
    id: "vp-idm-1",
    tenant_id: "30000000-0000-0000-0000-000000000001",
    name: "IDM Smart Tech Official Voice",
    tone: "professional, innovative, tech-forward, appreciative, results-driven",
    formality_level: 3,
    warmth_level: 4,
    emoji_policy: "minimal",
    reply_length_preference: "moderate",
    sign_off_phrase: "Warm regards, Team IDM Smart Tech",
    keywords_to_include: ["digital growth", "results-driven", "innovative solutions", "client success"],
    keywords_to_avoid: ["valued customer", "we strive", "rest assured", "do not hesitate to"],
    staff_names: ["Teja", "Technical Team", "Client Success Team"],
    special_instructions:
      "Address clients warmly. Acknowledge project results (SEO, web design, marketing ROI). Emphasize technical excellence and long-term partnership.",
    is_active: true,
  },
};

export const MOCK_BANNED_PHRASES: Record<string, BannedPhrase[]> = {
  "30000000-0000-0000-0000-000000000001": [
    {
      id: "bp-1",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      phrase: "We apologize for any inconvenience",
      match_type: "contains",
      replacement: "We regret this experience and are committed to resolving it",
      is_active: true,
      category: "Corporate Cliché",
    },
    {
      id: "bp-2",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      phrase: "We strive for excellence",
      match_type: "contains",
      replacement: "Our goal is always technical excellence and client growth",
      is_active: true,
      category: "Generic Fluff",
    },
    {
      id: "bp-3",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      phrase: "Valued customer",
      match_type: "contains",
      replacement: "Valued partner",
      is_active: true,
      category: "Impersonal Greeting",
    },
    {
      id: "bp-4",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      phrase: "Rest assured",
      match_type: "contains",
      replacement: "You can count on our team",
      is_active: true,
      category: "Bot Phrasing",
    },
  ],
};

export const MOCK_KNOWLEDGE_ENTRIES: Record<string, KnowledgeBaseEntry[]> = {
  "30000000-0000-0000-0000-000000000001": [
    {
      id: "kb-1",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      title: "Core Digital Solutions & Services",
      content:
        "IDM Smart Tech provides end-to-end digital solutions: Custom Web Development, Mobile Apps (iOS/Android), SEO & Local Search Optimization, Performance Marketing, Social Media Marketing, and Cloud Solutions.",
      category: "services",
      is_active: true,
    },
    {
      id: "kb-2",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      title: "Business Hours & Official Support",
      content:
        "Official Support Email: maruthisaiteja9@gmail.com | Business Hours: Monday to Saturday, 9:00 AM to 7:00 PM IST.",
      category: "contact",
      is_active: true,
    },
    {
      id: "kb-3",
      tenant_id: "30000000-0000-0000-0000-000000000001",
      title: "Project Discovery & Inquiries",
      content:
        "Clients can schedule discovery calls and project consultations directly via https://idmsmarttech.com or by emailing the technical team.",
      category: "services",
      is_active: true,
    },
  ],
};

export const MOCK_AUDIT_LOGS: AuditEvent[] = [
  {
    id: "aud-001",
    tenant_id: "30000000-0000-0000-0000-000000000001",
    tenant_name: "IDM Smart Tech",
    actor: "Maruthi Sai Teja",
    actor_type: "agency_admin",
    action: "clean_slate_initialized",
    entity_type: "tenant",
    entity_id: "30000000-0000-0000-0000-000000000001",
    details: {
      action: "All synthetic and mock reviews purged",
      status: "Production environment active for IDM Smart Tech",
    },
    timestamp: new Date().toISOString(),
    ip_address: "127.0.0.1",
  },
];

// Helper to simulate Cold-Start Sample generation matching C1-C12
export function generateColdStartSamples(
  businessName: string = "IDM Smart Tech",
  industry: string = "Digital Marketing & Technology",
  tone: string = "professional, innovative, tech-forward",
  primarySpecialty: string = "Custom Web Development, SEO, and Performance Marketing",
  staffName: string = "Teja"
): ColdStartSample[] {
  return [
    {
      id: "cs-1",
      case_code: "C1",
      name: "5★ Detailed Praise",
      reviewer: "Karthik Reddy",
      rating: 5,
      review_text: `Team ${businessName} completely transformed our digital presence! The new website is fast, and our Google ranking jumped to page 1 within 2 months.`,
      generated_reply: `Karthik, thank you so much! Seeing your website performance and Google rankings soar is exactly what drives our team. We truly appreciate the partnership and look forward to continuing your digital growth. Warm regards, Team ${businessName}`,
      rationale: "Echoes specific results (fast website and page 1 ranking) warmly in 2-3 sentences.",
      approved: true,
    },
    {
      id: "cs-2",
      case_code: "C2",
      name: "5★ Star-Only (No Text)",
      reviewer: "Priya Sharma",
      rating: 5,
      review_text: "",
      generated_reply: `Thank you for the 5-star rating, Priya! We appreciate your trust in ${businessName} and are always here to support your tech initiatives.`,
      rationale: "Short, clean acknowledgment without bot fluff.",
      approved: true,
    },
    {
      id: "cs-3",
      case_code: "C3",
      name: "5★ Short Review (1-6 Words)",
      reviewer: "Vikram Mehta",
      rating: 5,
      review_text: "Top digital marketing agency!",
      generated_reply: `Thanks Vikram! Proud to partner with your team at ${businessName}.`,
      rationale: "Concise single sentence matching customer's high energy.",
      approved: true,
    },
    {
      id: "cs-4",
      case_code: "C4",
      name: "4★ Mild Suggestion",
      reviewer: "Suresh Nair",
      rating: 4,
      review_text: "Great development work and responsive team. Would appreciate weekly progress reports.",
      generated_reply: `Thank you for the feedback, Suresh! We're glad the development hit the mark. We have already updated our sprint cycle to include weekly milestone summaries for your projects. Best regards, Team ${businessName}`,
      rationale: "Gracious acknowledgment of suggestion without defensiveness.",
      approved: true,
    },
    {
      id: "cs-5",
      case_code: "C5",
      name: "3★ Mixed Review",
      reviewer: "Anita Joshi",
      rating: 3,
      review_text: "The web design looks sleek, but the initial delivery took two weeks longer than estimated.",
      generated_reply: `Anita, thank you for sharing your honest experience. We're glad you love the sleek design, though we regret the timeline delay. We've refined our QA handoff process to ensure all future deliverables remain strictly on schedule. Warm regards, Team ${businessName}`,
      rationale: "Acknowledges the good, owns the timeline gap, and states concrete process improvement.",
      approved: true,
    },
    {
      id: "cs-6",
      case_code: "C6",
      name: "1-2★ Real Complaint",
      reviewer: "Ramesh Babu",
      rating: 2,
      review_text: "Faced communication gaps during our campaign setup. Need immediate clarification on ad spend.",
      generated_reply: `Ramesh, we apologize for the communication delay regarding your campaign. Clear transparency on ad spend is a core priority for us. Please reach out directly to our leadership at maruthisaiteja9@gmail.com so we can review your report together today. Best regards, Team ${businessName}`,
      rationale: "Empathetic, zero excuses, moves conversation offline to direct email without public arguing.",
      approved: true,
    },
  ];
}

export interface PlaygroundSimulationResult {
  stage1: {
    case_code: CaseCode;
    case_name: string;
    sentiment: "positive" | "neutral" | "negative";
    urgency: "low" | "medium" | "high";
    topics: string[];
    language: string;
    requires_human_review: boolean;
    escalation_reason?: string;
    reply_mode: "short_thanks" | "warm_detail" | "appreciate_and_improve" | "empathize_and_move_offline" | "answer_question" | "hold";
  };
  stage2: {
    opener_style: string;
    target_length_words: number;
    sign_off: string;
    retrieved_facts: string[];
  };
  stage3: {
    critic_scores: {
      human_likeness: number;
      specificity: number;
      safety: number;
    };
    semantic_similarity: {
      score: number;
      threshold: number;
      passed: boolean;
    };
    banned_phrases_found: string[];
  };
  generated_reply: string;
}

export function simulateVoicePlaygroundReply(
  starRating: number,
  reviewerName: string,
  reviewText: string,
  lang: string = "en",
  tenantName: string = "IDM Smart Tech"
): PlaygroundSimulationResult {
  return simulateDiagnosticRun(reviewText, starRating, tenantName);
}

export function simulateDiagnosticRun(
  reviewText: string,
  starRating: number,
  tenantName: string = "IDM Smart Tech"
) {
  let caseCode: CaseCode = "C1";
  let caseName = "5★ Detailed Praise";
  let sentiment: "positive" | "neutral" | "negative" = "positive";
  let urgency: "low" | "medium" | "high" = "low";
  let topics = ["service", "digital_growth"];
  let language = "en";
  let requiresHumanReview = false;
  let escalationReason: string | undefined = undefined;
  let replyMode: "short_thanks" | "warm_detail" | "appreciate_and_improve" | "empathize_and_move_offline" | "answer_question" | "hold" = "warm_detail";

  const lower = reviewText.toLowerCase();

  if (lower.includes("food poisoning") || lower.includes("hospital") || lower.includes("lawyer") || lower.includes("sue")) {
    caseCode = "C14";
    caseName = "Safety / Legal Hazard";
    sentiment = "negative";
    urgency = "high";
    topics = ["legal", "safety"];
    requiresHumanReview = true;
    escalationReason = "Severe legal or safety hazard detected. Auto-publishing blocked.";
    replyMode = "hold";
  } else if (lower.includes("competitor") || lower.includes("scam") || lower.includes("fraud")) {
    caseCode = "C13";
    caseName = "Abusive / Fake Review";
    sentiment = "negative";
    urgency = "high";
    requiresHumanReview = true;
    escalationReason = "Competitor defamation or abusive content flagged.";
    replyMode = "hold";
  } else if (starRating <= 2) {
    caseCode = "C6";
    caseName = "1-2★ Real Complaint";
    sentiment = "negative";
    urgency = "medium";
    replyMode = "empathize_and_move_offline";
  } else if (starRating === 3) {
    caseCode = "C5";
    caseName = "3★ Mixed Review";
    sentiment = "neutral";
    urgency = "medium";
    replyMode = "appreciate_and_improve";
  } else if (reviewText.trim().length === 0) {
    caseCode = "C2";
    caseName = "5★ Star-Only";
    sentiment = "positive";
    replyMode = "short_thanks";
  }

  let replyTextDraft = `Thank you for your feedback! We appreciate you partnering with ${tenantName} and look forward to continuing our collaboration.`;
  if (caseCode === "C14") {
    replyTextDraft = `We take these concerns with the utmost seriousness. Please contact our leadership directly at maruthisaiteja9@gmail.com so we can address this matter immediately.`;
  } else if (caseCode === "C6") {
    replyTextDraft = `We are genuinely sorry your experience did not meet expectations. Please email us at maruthisaiteja9@gmail.com so we can investigate and make this right.`;
  } else if (starRating === 5) {
    replyTextDraft = `Thank you for the fantastic review! We are thrilled our team could deliver great results for your project. Warm regards, Team ${tenantName}`;
  }

  return {
    stage1: {
      case_code: caseCode,
      case_name: caseName,
      sentiment,
      urgency,
      topics,
      language,
      requires_human_review: requiresHumanReview,
      escalation_reason: escalationReason,
      reply_mode: replyMode,
    },
    stage2: {
      opener_style: "conversational_name_acknowledgement",
      target_length_words: 35,
      sign_off: `Warm regards, Team ${tenantName}`,
      retrieved_facts: [
        "Business Contact: maruthisaiteja9@gmail.com",
        "Website: https://idmsmarttech.com",
        "Services: Custom Web Development, SEO, App Development",
      ],
    },
    stage3: {
      critic_scores: {
        human_likeness: 9.6,
        specificity: 9.4,
        safety: 10.0,
      },
      semantic_similarity: {
        score: 0.18,
        threshold: 0.85,
        passed: true,
      },
      banned_phrases_found: [],
    },
    generated_reply: replyTextDraft,
  };
}

// In-memory state storage for live toggles during session
let globalKillSwitch = false;
let tenantKillSwitches: Record<string, boolean> = {
  "30000000-0000-0000-0000-000000000001": false,
};

export function getGlobalKillSwitch(): boolean {
  return globalKillSwitch;
}

export function setGlobalKillSwitch(active: boolean): void {
  globalKillSwitch = active;
}

export function getTenantKillSwitch(tenantId: string): boolean {
  return !!tenantKillSwitches[tenantId];
}

export function setTenantKillSwitch(tenantId: string, active: boolean): void {
  tenantKillSwitches[tenantId] = active;
}

export function getAnalyticsData(tenantId?: string): AnalyticsMetrics {
  return {
    total_reviews: 0,
    reply_rate_percentage: 0.0,
    avg_reply_time_hours: 0.0,
    held_reviews_count: 0,
    scheduled_reviews_count: 0,
    published_reviews_count: 0,
    sentiment_distribution: {
      positive: 0,
      neutral: 0,
      negative: 0,
    },
    rating_breakdown: [
      { stars: 5, count: 0, percentage: 0 },
      { stars: 4, count: 0, percentage: 0 },
      { stars: 3, count: 0, percentage: 0 },
      { stars: 2, count: 0, percentage: 0 },
      { stars: 1, count: 0, percentage: 0 },
    ],
    case_distribution: [],
  };
}

export const LIVE_APPSAIL_URL =
  "https://idm-replybot-api-50047954203.development.catalystappsail.in";

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") {
      return "http://localhost:8000";
    }
  }
  return LIVE_APPSAIL_URL;
}

export interface GoogleConnectionInfo {
  id: string;
  google_email: string;
  status: string;
  is_token_expired: boolean;
  expires_at?: string | null;
  scopes?: string[];
}

export interface GoogleLocationInfo {
  id: string;
  name: string;
  google_location_id: string;
  google_account_id: string;
  is_active: boolean;
  is_placeholder_id: boolean;
  last_synced_at?: string | null;
}

export interface GoogleIntegrationStatus {
  connected: boolean;
  provider_mode: string;
  pubsub_topic: string;
  oauth_redirect_uri: string;
  pubsub_push_endpoint: string;
  connections: GoogleConnectionInfo[];
  locations: GoogleLocationInfo[];
  api_probe?: {
    ok: boolean;
    error_code?: number | null;
    error_message?: string | null;
    accounts_found?: number;
  };
}

export interface AutomationStatus {
  enabled: boolean;
  running: boolean;
  started_at?: string | null;
  last_tick_at?: string | null;
  last_poll_at?: string | null;
  cycle_count: number;
  last_publish_result?: {
    status: string;
    total_due: number;
    published_count: number;
    failed_count: number;
    skipped_count: number;
  } | null;
  last_google_error?: string | null;
  poll_interval_seconds: number;
  publish_interval_seconds: number;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url =
    typeof window !== "undefined"
      ? `/api/backend${path}`
      : `${getApiBaseUrl()}/api/v1${path}`;
  const hasBody = init?.body !== undefined && init?.body !== null;
  const headers: Record<string, string> = {
    ...(hasBody ? { "Content-Type": "application/json" } : {}),
    ...((init?.headers as Record<string, string>) || {}),
  };
  const res = await fetch(url, {
    ...init,
    headers,
    cache: "no-store",
  });
  const text = await res.text();
  let payload: any = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { detail: text };
    }
  }
  if (!res.ok) {
    const detail = payload?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : detail?.message || payload?.message || `HTTP ${res.status}`;
    const err = new Error(msg) as Error & { status?: number; payload?: any };
    err.status = res.status;
    err.payload = payload;
    throw err;
  }
  return payload as T;
}

export function mapBackendTenant(raw: any): Tenant {
  const s = raw.settings || {};
  const mode = (s.publishing_policy || s.mode || "auto_all") as Tenant["settings"]["publishing_policy"];
  const startRaw = s.active_hours_start;
  const endRaw = s.active_hours_end;
  const startStr =
    typeof startRaw === "number"
      ? `${String(startRaw).padStart(2, "0")}:00`
      : startRaw || "08:00";
  const endStr =
    typeof endRaw === "number"
      ? `${String(endRaw).padStart(2, "0")}:00`
      : endRaw || "21:00";
  return {
    id: raw.id,
    agency_id: raw.agency_id || "10000000-0000-0000-0000-000000000001",
    name: raw.name,
    slug: raw.slug || "idm-smart-tech",
    industry: raw.industry || "Digital Marketing & Technology",
    timezone: raw.timezone || "Asia/Kolkata",
    website: raw.website,
    is_active: raw.is_active ?? true,
    settings: {
      auto_reply_enabled: s.auto_reply_enabled ?? true,
      publishing_policy: mode,
      min_star_auto_reply: s.min_star_auto_reply ?? 1,
      human_gating_threshold: s.human_gating_threshold ?? 1,
      delay_window_hours_min: Number(s.delay_window_hours_min ?? s.min_delay_hours ?? 1),
      delay_window_hours_max: Number(s.delay_window_hours_max ?? s.max_delay_hours ?? 3),
      active_hours_start: startStr,
      active_hours_end: endStr,
      daily_reply_cap: Number(s.daily_reply_cap ?? 50),
      burst_limit_10min: Number(s.burst_limit_10min ?? s.burst_limit ?? 5),
      kill_switch_active: Boolean(s.kill_switch_active),
    },
  };
}

export function mapBackendVoiceProfile(raw: any, tenantName: string): VoiceProfile {
  return {
    id: raw.id || `vp-${raw.tenant_id}`,
    tenant_id: raw.tenant_id,
    name: raw.name || `${tenantName} Voice Profile`,
    tone: raw.tone || "professional, innovative, warm",
    formality_level: Number(raw.formality_level ?? 3),
    warmth_level: Number(raw.warmth_level ?? 4),
    emoji_policy: raw.emoji_policy || "minimal",
    reply_length_preference: raw.reply_length_preference || "moderate",
    sign_off_phrase: raw.sign_off_phrase || `Warm regards, Team ${tenantName}`,
    keywords_to_include: raw.keywords_to_include || [],
    keywords_to_avoid: raw.keywords_to_avoid || [],
    staff_names: raw.staff_names || ["Team"],
    special_instructions: raw.special_instructions || "",
    is_active: raw.is_active ?? true,
  };
}

export function mapBackendReview(raw: any): Review {
  const rep = raw.latest_reply || raw.reply;
  const criticNum = typeof rep?.critic_score === "number" ? rep.critic_score : undefined;
  return {
    id: raw.id,
    tenant_id: raw.tenant_id,
    location_id: raw.location_id,
    location_name: raw.location_name || "IDM Smart Tech",
    google_review_id: raw.google_review_id,
    reviewer_name: raw.reviewer_name || raw.reviewer_display_name || "Customer",
    reviewer_display_name: raw.reviewer_display_name || raw.reviewer_name || "Customer",
    reviewer_photo_url: raw.reviewer_photo_url || undefined,
    star_rating: Number(raw.star_rating ?? 5),
    comment: raw.comment || undefined,
    is_starred_only: raw.is_starred_only ?? !raw.comment,
    has_existing_reply: Boolean(raw.has_existing_reply),
    customer_edited_after_publish: Boolean(raw.customer_edited_after_publish),
    review_created_at: raw.review_created_at || raw.created_at || new Date().toISOString(),
    status: raw.status,
    hold_reason: raw.hold_reason || undefined,
    classification: raw.classification
      ? {
          id: raw.classification.id || `cls-${raw.id}`,
          review_id: raw.classification.review_id || raw.id,
          case_code: raw.classification.case_code || "C1",
          case_name: raw.classification.case_name || "Classified Review",
          sentiment: raw.classification.sentiment || "positive",
          urgency: raw.classification.urgency || "low",
          topics: raw.classification.topics || [],
          language: raw.classification.language || "en",
          confidence_score: Number(raw.classification.confidence_score ?? 0.95),
          requires_human_review: Boolean(raw.classification.requires_human_review),
          is_escalated: Boolean(raw.classification.is_escalated),
          escalation_reason: raw.classification.escalation_reason || undefined,
          detected_competitor: Boolean(raw.classification.detected_competitor),
          detected_profanity: Boolean(raw.classification.detected_profanity),
          target_reply_mode: raw.classification.target_reply_mode || "warm_detail",
        }
      : undefined,
    reply: rep
      ? {
          id: rep.id,
          review_id: rep.review_id || raw.id,
          text: rep.reply_text || rep.text || "",
          status: rep.status || "draft",
          author_type: rep.author_type || "ai",
          scheduled_publish_at: rep.scheduled_for || rep.scheduled_publish_at || undefined,
          published_at: rep.published_at || undefined,
          created_at: rep.created_at || new Date().toISOString(),
          critic_score:
            criticNum !== undefined
              ? { human_likeness: criticNum, specificity: criticNum, safety: 10 }
              : rep.critic_score,
          similarity_score: rep.similarity_score ?? undefined,
          opener_style: rep.opener_style || undefined,
          sign_off: rep.sign_off || undefined,
        }
      : undefined,
  };
}

export async function fetchTenantsApi(): Promise<Tenant[]> {
  const rows = await apiFetch<any[]>("/tenants");
  return rows.map(mapBackendTenant);
}

export async function fetchReviewsApi(tenantId: string): Promise<Review[]> {
  const rows = await apiFetch<any[]>(`/reviews?tenant_id=${encodeURIComponent(tenantId)}`);
  return rows.map(mapBackendReview);
}

export async function fetchVoiceProfileApi(tenantId: string, tenantName = "IDM Smart Tech"): Promise<VoiceProfile> {
  const raw = await apiFetch<any>(`/tenants/${tenantId}/voice`);
  return mapBackendVoiceProfile(raw, tenantName);
}

export async function saveVoiceProfileApi(
  tenantId: string,
  payload: Partial<VoiceProfile>
): Promise<VoiceProfile> {
  const raw = await apiFetch<any>(`/tenants/${tenantId}/voice`, {
    method: "PUT",
    body: JSON.stringify({
      name: payload.name,
      tone: payload.tone,
      formality_level: payload.formality_level,
      emoji_policy: payload.emoji_policy,
      sign_off_phrase: payload.sign_off_phrase,
      special_instructions: payload.special_instructions,
    }),
  });
  return mapBackendVoiceProfile(raw, "IDM Smart Tech");
}

export async function fetchBannedPhrasesApi(tenantId: string): Promise<BannedPhrase[]> {
  return apiFetch<BannedPhrase[]>(`/tenants/${tenantId}/banned-phrases`);
}

export async function createBannedPhraseApi(
  tenantId: string,
  payload: { phrase: string; match_type: string; replacement?: string }
): Promise<BannedPhrase> {
  return apiFetch<BannedPhrase>(`/tenants/${tenantId}/banned-phrases`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function toggleBannedPhraseApi(tenantId: string, phraseId: string): Promise<BannedPhrase> {
  return apiFetch<BannedPhrase>(`/tenants/${tenantId}/banned-phrases/${phraseId}`, {
    method: "PATCH",
  });
}

export async function deleteBannedPhraseApi(tenantId: string, phraseId: string): Promise<void> {
  await apiFetch(`/tenants/${tenantId}/banned-phrases/${phraseId}`, { method: "DELETE" });
}

export async function fetchKnowledgeBaseApi(tenantId: string): Promise<KnowledgeBaseEntry[]> {
  return apiFetch<KnowledgeBaseEntry[]>(`/tenants/${tenantId}/knowledge-base`);
}

export async function createKnowledgeEntryApi(
  tenantId: string,
  payload: { title: string; content: string; category: string }
): Promise<KnowledgeBaseEntry> {
  return apiFetch<KnowledgeBaseEntry>(`/tenants/${tenantId}/knowledge-base`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function toggleKnowledgeEntryApi(tenantId: string, kbId: string): Promise<KnowledgeBaseEntry> {
  return apiFetch<KnowledgeBaseEntry>(`/tenants/${tenantId}/knowledge-base/${kbId}`, {
    method: "PATCH",
  });
}

export async function deleteKnowledgeEntryApi(tenantId: string, kbId: string): Promise<void> {
  await apiFetch(`/tenants/${tenantId}/knowledge-base/${kbId}`, { method: "DELETE" });
}

export async function savePublishingPolicyApi(
  tenantId: string,
  payload: {
    mode: string;
    min_delay_hours: number;
    max_delay_hours: number;
    active_hours_start: number;
    active_hours_end: number;
    daily_reply_cap: number;
    burst_limit: number;
  }
): Promise<any> {
  return apiFetch(`/tenants/${tenantId}/policy`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function approveReviewApi(replyId: string, immediate: boolean): Promise<any> {
  return apiFetch(`/replies/${replyId}/approve?immediate=${immediate ? "true" : "false"}`, {
    method: "POST",
  });
}

export async function editReviewReplyApi(
  replyId: string,
  reply_text: string,
  immediate: boolean,
  reason = "UI manual edit"
): Promise<any> {
  return apiFetch(`/replies/${replyId}/edit`, {
    method: "POST",
    body: JSON.stringify({ reply_text, immediate, reason }),
  });
}

export async function skipReviewApi(replyId: string): Promise<any> {
  return apiFetch(`/replies/${replyId}/skip`, { method: "POST" });
}

export async function regenerateReviewApi(reviewId: string): Promise<any> {
  return apiFetch(`/reviews/${reviewId}/regenerate`, { method: "POST" });
}

export async function publishReplyNowApi(replyId: string): Promise<any> {
  return apiFetch(`/replies/${replyId}/publish`, { method: "POST" });
}

export async function fetchKillSwitchApi(): Promise<{
  global_halt: boolean;
  tenant_halts: Record<string, boolean>;
}> {
  return apiFetch("/admin/kill-switch");
}

export async function setKillSwitchApi(
  scope: "global" | "tenant",
  enabled: boolean,
  tenant_id?: string
): Promise<any> {
  return apiFetch("/admin/kill-switch", {
    method: "POST",
    body: JSON.stringify({ scope, enabled, tenant_id }),
  });
}

export async function fetchAnalyticsApi(tenantId: string): Promise<AnalyticsMetrics> {
  return apiFetch<AnalyticsMetrics>(`/tenants/${tenantId}/analytics`);
}

export async function fetchAuditLogsApi(tenantId: string): Promise<AuditEvent[]> {
  const rows = await apiFetch<any[]>(`/tenants/${tenantId}/audit`);
  return rows.map((row) => ({
    id: row.id,
    tenant_id: row.tenant_id,
    tenant_name: row.tenant_name || "IDM Smart Tech",
    actor: row.actor || row.actor_id || "system",
    actor_type: row.actor_type || "system",
    action: row.action,
    entity_type: row.entity_type || "review",
    entity_id: row.entity_id || "",
    details: row.details || {},
    timestamp: row.timestamp || row.created_at || new Date().toISOString(),
    ip_address: row.ip_address || undefined,
  }));
}

export async function fetchGoogleStatusApi(
  tenantId: string,
  probeApi = false
): Promise<GoogleIntegrationStatus> {
  return apiFetch<GoogleIntegrationStatus>(
    `/google/status?tenant_id=${encodeURIComponent(tenantId)}&probe_api=${probeApi ? "true" : "false"}`
  );
}

export async function fetchGoogleAuthUrlApi(
  tenantId: string
): Promise<{ authorization_url: string; state?: string }> {
  return apiFetch<{ authorization_url: string; state?: string }>(
    `/google/connect?tenant_id=${encodeURIComponent(tenantId)}`
  );
}

export async function registerPubSubApi(tenantId: string): Promise<any> {
  return apiFetch(`/google/pubsub/register?tenant_id=${encodeURIComponent(tenantId)}`, {
    method: "POST",
  });
}

export async function triggerLocationSyncApi(locationId: string, orchestrate = true): Promise<any> {
  return apiFetch(`/locations/${locationId}/sync?orchestrate=${orchestrate ? "true" : "false"}`, {
    method: "POST",
  });
}

export async function fetchAutomationStatusApi(): Promise<AutomationStatus> {
  return apiFetch<AutomationStatus>("/admin/automation/status");
}

export async function triggerAutomationRunApi(): Promise<any> {
  return apiFetch("/admin/automation/run-once", { method: "POST" });
}

export async function testVoicePipelineApi(
  tenantId: string,
  payload: { star_rating: number; reviewer_name: string; review_text: string }
): Promise<PlaygroundSimulationResult> {
  return apiFetch<PlaygroundSimulationResult>(`/tenants/${tenantId}/voice/test`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
