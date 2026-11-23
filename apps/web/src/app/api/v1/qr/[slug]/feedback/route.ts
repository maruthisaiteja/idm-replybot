import { NextRequest, NextResponse } from "next/server";
import { addPrivateFeedback } from "@/lib/qr-store";

export async function POST(
  request: NextRequest,
  { params }: { params: { slug: string } }
) {
  const { slug } = params;

  try {
    const body = await request.json();
    const { star_rating, feedback_text, customer_name, customer_phone, customer_email } = body;

    if (!feedback_text || typeof star_rating !== "number") {
      return NextResponse.json(
        { error: "Invalid feedback payload" },
        { status: 400 }
      );
    }

    const saved = addPrivateFeedback(slug, {
      star_rating,
      feedback_text,
      customer_name,
      customer_phone,
      customer_email,
    });

    return NextResponse.json({
      status: "received",
      message: "Thank you for letting us know. Your comments have been shared privately with our management team for immediate resolution.",
      feedback_id: saved.id,
    });
  } catch (error) {
    console.error("Failed to submit private feedback:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
