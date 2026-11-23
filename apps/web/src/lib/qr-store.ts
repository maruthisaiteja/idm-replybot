export interface CampaignData {
  id: string;
  tenant_id: string;
  location_id?: string;
  slug: string;
  title: string;
  business_name: string;
  industry: string;
  target_type: string;
  google_place_id: string;
  google_review_url: string;
  min_public_rating: number;
  theme_color: string;
  call_to_action: string;
  scans_count: number;
  positive_clicks_count: number;
  private_feedbacks_count: number;
  is_active: boolean;
  available_tags: string[];
  created_at: string;
}

export interface PrivateFeedbackData {
  id: string;
  tenant_id: string;
  campaign_id: string;
  customer_name: string;
  customer_phone?: string;
  customer_email?: string;
  star_rating: number;
  feedback_text: string;
  status: "new" | "in_progress" | "resolved";
  resolution_notes?: string;
  created_at: string;
}

// In-memory persistent state across serverless invocations within runtime
let campaigns: CampaignData[] = [
  {
    id: "camp-idm-1",
    tenant_id: "30000000-0000-0000-0000-000000000001",
    location_id: "loc-idm-1",
    slug: "idm-smart-tech",
    title: "IDM Smart Tech - Official Smart Standee",
    business_name: "IDM Smart Tech",
    industry: "Digital Marketing, Web & App Development, Tech Solutions",
    target_type: "google_review",
    google_place_id: "ChIJidm-smart-tech",
    google_review_url: "https://search.google.com/local/writereview?placeid=ChIJidm-smart-tech",
    min_public_rating: 4,
    theme_color: "#2563eb",
    call_to_action: "Scan to rate your experience & share your feedback",
    scans_count: 5,
    positive_clicks_count: 3,
    private_feedbacks_count: 1,
    is_active: true,
    available_tags: [
      "Fast Turnaround",
      "Quality Work",
      "Great Communication",
      "SEO Results",
      "Web Development",
      "Highly Recommended",
    ],
    created_at: new Date().toISOString(),
  },
];

let feedbacks: PrivateFeedbackData[] = [
  {
    id: "fb-seed-1",
    tenant_id: "30000000-0000-0000-0000-000000000001",
    campaign_id: "camp-idm-1",
    customer_name: "Ramesh Sharma",
    customer_phone: "+91 98480 22334",
    customer_email: "ramesh.sharma@example.com",
    star_rating: 2,
    feedback_text: "The delivery of our landing page revision was delayed by 2 days. The design looks decent but timeliness needs improvement.",
    status: "new",
    resolution_notes: "Customer contacted via phone on Nov 21; revised delivery schedule agreed upon.",
    created_at: new Date(Date.now() - 24 * 3600 * 1000).toISOString(),
  },
];

export function getCampaignBySlug(slug: string): CampaignData | undefined {
  return campaigns.find((c) => c.slug === slug || c.slug === "idm-smart-tech");
}

export function getAllCampaigns(): CampaignData[] {
  return campaigns;
}

export function incrementCampaignScan(slug: string): void {
  const camp = getCampaignBySlug(slug);
  if (camp) {
    camp.scans_count += 1;
  }
}

export function incrementPositiveClick(slug: string): void {
  const camp = getCampaignBySlug(slug);
  if (camp) {
    camp.positive_clicks_count += 1;
  }
}

export function addPrivateFeedback(
  slug: string,
  data: {
    star_rating: number;
    feedback_text: string;
    customer_name?: string;
    customer_phone?: string;
    customer_email?: string;
  }
): PrivateFeedbackData {
  const camp = getCampaignBySlug(slug) || campaigns[0];
  const newFeedback: PrivateFeedbackData = {
    id: `fb-${Date.now()}`,
    tenant_id: camp.tenant_id,
    campaign_id: camp.id,
    customer_name: data.customer_name || "Anonymous Customer",
    customer_phone: data.customer_phone,
    customer_email: data.customer_email,
    star_rating: data.star_rating,
    feedback_text: data.feedback_text,
    status: "new",
    created_at: new Date().toISOString(),
  };

  feedbacks.unshift(newFeedback);
  camp.private_feedbacks_count += 1;
  return newFeedback;
}

export function getAllFeedbacks(): PrivateFeedbackData[] {
  return feedbacks;
}

export function updateFeedbackStatus(
  id: string,
  status: "new" | "in_progress" | "resolved",
  resolution_notes?: string
): PrivateFeedbackData | null {
  const fb = feedbacks.find((item) => item.id === id);
  if (fb) {
    fb.status = status;
    if (resolution_notes !== undefined) {
      fb.resolution_notes = resolution_notes;
    }
    return fb;
  }
  return null;
}

export async function generateReviewsWithGemini(
  businessName: string,
  industry: string,
  tags: string[],
  notes?: string
): Promise<string[]> {
  const apiKey = process.env.GEMINI_API_KEY;
  const tagsStr = tags.length > 0 ? tags.join(", ") : "Professional service, great communication, top quality";
  const notesStr = notes ? `Customer extra note: "${notes}"` : "";

  if (apiKey) {
    try {
      const prompt = `You are helping a customer write a genuine, natural 5-star Google review for '${businessName}' (${industry}).
Customer highlights selected: ${tagsStr}. ${notesStr}

Write exactly 3 distinct review options:
Option 1: Short & enthusiastic (1-2 sentences)
Option 2: Detailed and professional with local/service keywords (2-3 sentences)
Option 3: Results & outcome-focused (2-3 sentences)

Do NOT sound like a corporate robot or AI bot. Sound like an authentic happy customer.
Return ONLY valid JSON in this exact structure without markdown backticks:
{"options": ["text 1", "text 2", "text 3"]}`;

      const res = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${apiKey}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: {
              temperature: 0.7,
              responseMimeType: "application/json",
            },
          }),
        }
      );

      if (res.ok) {
        const data = await res.json();
        const textContent = data?.candidates?.[0]?.content?.parts?.[0]?.text;
        if (textContent) {
          const parsed = JSON.parse(textContent);
          if (Array.isArray(parsed.options) && parsed.options.length > 0) {
            return parsed.options;
          }
        }
      }
    } catch (e) {
      console.warn("Gemini API call error, falling back to smart dynamic generator:", e);
    }
  }

  // High quality smart dynamic fallback
  const firstTag = tags[0] || "exceptional service";
  const secondTag = tags[1] || "great communication";

  return [
    `Had a wonderful experience with ${businessName}! The team was very supportive and delivered ${firstTag.toLowerCase()}. Highly recommended!`,
    `Super impressed by ${businessName}. Their ${industry.toLowerCase()} expertise is top-notch, especially regarding ${firstTag.toLowerCase()} and ${secondTag.toLowerCase()}. Will definitely work with them again!`,
    `Outstanding results from ${businessName}! They exceeded our expectations with prompt delivery and professional support throughout the process. Truly 5-star quality!`,
  ];
}
