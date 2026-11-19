export type CaseCode =
  | "C1"
  | "C2"
  | "C3"
  | "C4"
  | "C5"
  | "C6"
  | "C7"
  | "C8"
  | "C9"
  | "C10"
  | "C11"
  | "C12"
  | "C13"
  | "C14";

export type ReviewStatus =
  | "new"
  | "classified"
  | "generated"
  | "gated"
  | "scheduled"
  | "published"
  | "held"
  | "failed"
  | "already_replied";

export type ReplyStatus =
  | "draft"
  | "scheduled"
  | "published"
  | "held"
  | "failed"
  | "skipped";

export type Sentiment = "positive" | "neutral" | "negative";
export type Urgency = "low" | "medium" | "high" | "critical";
export type EmojiPolicy = "never" | "minimal" | "encouraged";
export type PublishingPolicy = "auto_all" | "auto_positive_only" | "approve_all";

export interface TenantSettings {
  auto_reply_enabled: boolean;
  publishing_policy: PublishingPolicy;
  min_star_auto_reply: number;
  human_gating_threshold: number;
  delay_window_hours_min: number;
  delay_window_hours_max: number;
  active_hours_start: string;
  active_hours_end: string;
  daily_reply_cap: number;
  burst_limit_10min: number;
  kill_switch_active: boolean;
}

export interface Tenant {
  id: string;
  agency_id: string;
  name: string;
  slug: string;
  industry: string;
  timezone: string;
  website?: string;
  is_active: boolean;
  settings: TenantSettings;
}

export interface Location {
  id: string;
  tenant_id: string;
  name: string;
  store_code: string;
  address: string;
  phone_number?: string;
  timezone: string;
  is_active: boolean;
  review_count: number;
  average_rating: number;
}

export interface Classification {
  id: string;
  review_id: string;
  case_code: CaseCode;
  case_name: string;
  sentiment: Sentiment;
  urgency: Urgency;
  topics: string[];
  language: string;
  confidence_score: number;
  requires_human_review: boolean;
  is_escalated: boolean;
  escalation_reason?: string;
  detected_competitor: boolean;
  detected_profanity: boolean;
  target_reply_mode: string;
}

export interface Reply {
  id: string;
  review_id: string;
  text: string;
  status: ReplyStatus;
  author_type: "ai" | "human";
  scheduled_publish_at?: string;
  published_at?: string;
  created_at: string;
  critic_score?: {
    human_likeness: number;
    specificity: number;
    safety: number;
  };
  similarity_score?: number;
  opener_style?: string;
  sign_off?: string;
}

export interface Review {
  id: string;
  tenant_id: string;
  location_id: string;
  location_name: string;
  google_review_id: string;
  reviewer_name: string;
  reviewer_display_name: string;
  reviewer_photo_url?: string;
  star_rating: number;
  comment?: string;
  is_starred_only: boolean;
  has_existing_reply: boolean;
  customer_edited_after_publish: boolean;
  review_created_at: string;
  status: ReviewStatus;
  hold_reason?: string;
  classification?: Classification;
  reply?: Reply;
}

export interface VoiceProfile {
  id: string;
  tenant_id: string;
  name: string;
  tone: string;
  formality_level: number; // 1 to 5
  warmth_level: number; // 1 to 5
  emoji_policy: EmojiPolicy;
  reply_length_preference: "concise" | "moderate" | "detailed";
  sign_off_phrase?: string;
  keywords_to_include: string[];
  keywords_to_avoid: string[];
  staff_names: string[];
  special_instructions?: string;
  is_active: boolean;
}

export interface BannedPhrase {
  id: string;
  tenant_id: string;
  phrase: string;
  match_type: "exact" | "contains" | "regex";
  replacement?: string;
  is_active: boolean;
  category?: string;
}

export interface KnowledgeBaseEntry {
  id: string;
  tenant_id: string;
  title: string;
  content: string;
  category: "general" | "hours" | "services" | "pricing" | "policy" | "contact" | "faq";
  is_active: boolean;
}

export interface AuditEvent {
  id: string;
  tenant_id?: string;
  tenant_name?: string;
  actor: string;
  actor_type: "ai_pipeline" | "agency_admin" | "tenant_owner" | "system";
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, any>;
  timestamp: string;
  ip_address?: string;
}

export interface ColdStartSample {
  id: string;
  case_code: CaseCode;
  name: string;
  reviewer: string;
  rating: number;
  review_text: string;
  generated_reply: string;
  rationale: string;
  approved: boolean;
}

export interface AnalyticsMetrics {
  total_reviews: number;
  reply_rate_percentage: number;
  avg_reply_time_hours: number;
  held_reviews_count: number;
  scheduled_reviews_count: number;
  published_reviews_count: number;
  sentiment_distribution: {
    positive: number;
    neutral: number;
    negative: number;
  };
  rating_breakdown: {
    stars: number;
    count: number;
    percentage: number;
  }[];
  case_distribution: {
    case_code: CaseCode;
    case_name: string;
    count: number;
    percentage: number;
  }[];
}
