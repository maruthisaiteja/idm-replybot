import { NextRequest, NextResponse } from "next/server";
import { getCampaignBySlug, incrementCampaignScan } from "@/lib/qr-store";

export async function GET(
  request: NextRequest,
  { params }: { params: { slug: string } }
) {
  const { slug } = params;
  const campaign = getCampaignBySlug(slug);

  if (!campaign) {
    return NextResponse.json(
      { error: "Campaign not found" },
      { status: 404 }
    );
  }

  // Increment scan count analytics
  incrementCampaignScan(slug);

  return NextResponse.json({
    slug: campaign.slug,
    business_name: campaign.business_name,
    industry: campaign.industry,
    theme_color: campaign.theme_color,
    min_public_rating: campaign.min_public_rating,
    call_to_action: campaign.call_to_action,
    google_review_url: campaign.google_review_url,
    available_tags: campaign.available_tags,
  });
}
