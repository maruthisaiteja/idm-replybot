import { NextResponse } from "next/server";
import { getAllCampaigns } from "@/lib/qr-store";

export async function GET() {
  const campaigns = getAllCampaigns();
  return NextResponse.json(
    campaigns.map((c) => ({
      id: c.id,
      tenant_id: c.tenant_id,
      location_id: c.location_id,
      slug: c.slug,
      title: c.title,
      business_name: c.business_name,
      industry: c.industry,
      target_type: c.target_type,
      google_place_id: c.google_place_id,
      google_review_url: c.google_review_url,
      min_public_rating: c.min_public_rating,
      theme_color: c.theme_color,
      call_to_action: c.call_to_action,
      scans_count: c.scans_count,
      positive_clicks_count: c.positive_clicks_count,
      private_feedbacks_count: c.private_feedbacks_count,
      is_active: c.is_active,
      created_at: c.created_at,
    }))
  );
}
