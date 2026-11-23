import { NextResponse } from "next/server";
import { getAllFeedbacks } from "@/lib/qr-store";

export async function GET() {
  const feedbacks = getAllFeedbacks();
  return NextResponse.json(feedbacks);
}
