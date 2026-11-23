import { NextRequest, NextResponse } from "next/server";
import { getCampaignBySlug, generateReviewsWithGemini } from "@/lib/qr-store";

export async function POST(
  request: NextRequest,
  { params }: { params: { slug: string } }
) {
  const { slug } = params;
  const campaign = getCampaignBySlug(slug);

  const businessName = campaign?.business_name || "IDM Smart Tech";
  const industry = campaign?.industry || "Digital Marketing, Web & App Development, Tech Solutions";

  try {
    const body = await request.json();
    const { selected_tags = [], customer_notes = "" } = body;

    const options = await generateReviewsWithGemini(
      businessName,
      industry,
      selected_tags,
      customer_notes
    );

    return NextResponse.json({
      status: "success",
      business_name: businessName,
      options,
    });
  } catch (error) {
    console.error("AI review generation failed:", error);
    return NextResponse.json({
      status: "fallback",
      business_name: businessName,
      options: [
        `Had a great experience with ${businessName}! The team was very professional and delivered outstanding results. Highly recommended!`,
        `Super impressed by the quality of work from ${businessName}. Communication was smooth and their technical expertise is top notch.`,
        `Excellent digital services from ${businessName}. Reliable, responsive, and truly results-oriented. Will definitely work with them again!`,
      ],
    });
  }
}
