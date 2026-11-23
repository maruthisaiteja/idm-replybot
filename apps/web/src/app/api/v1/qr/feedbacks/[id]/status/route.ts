import { NextRequest, NextResponse } from "next/server";
import { updateFeedbackStatus } from "@/lib/qr-store";

export async function PATCH(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  const { id } = params;

  try {
    const body = await request.json();
    const { status, resolution_notes } = body;

    const updated = updateFeedbackStatus(id, status, resolution_notes);
    if (!updated) {
      return NextResponse.json(
        { error: "Feedback not found" },
        { status: 404 }
      );
    }

    return NextResponse.json(updated);
  } catch (error) {
    console.error("Failed to update feedback status:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
