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
    reply_rate_percentage: 100.0,
    avg_reply_time_hours: 1.5,
    held_reviews_count: 0,
    scheduled_reviews_count: 0,
    published_reviews_count: 0,
    sentiment_distribution: {
      positive: 100,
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
