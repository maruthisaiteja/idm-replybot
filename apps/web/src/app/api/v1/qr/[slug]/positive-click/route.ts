import { NextRequest, NextResponse } from "next/server";
import { incrementPositiveClick } from "@/lib/qr-store";

export async function POST(
  request: NextRequest,
  { params }: { params: { slug: string } }
) {
  const { slug } = params;
  incrementPositiveClick(slug);
  return NextResponse.json({ status: "ok" });
}
