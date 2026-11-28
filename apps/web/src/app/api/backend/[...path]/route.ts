import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const LIVE_APPSAIL_URL =
  "https://idm-replybot-api-50047954203.development.catalystappsail.in";

function getUpstreamBaseUrl(): string {
  const configured =
    process.env.BACKEND_API_URL?.trim() || process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  if (process.env.NODE_ENV === "development") {
    return "http://localhost:8000";
  }
  return LIVE_APPSAIL_URL;
}

async function proxyRequest(
  req: NextRequest,
  context: { params: { path?: string[] } }
): Promise<NextResponse> {
  const segments = context.params.path || [];
  const targetPath = segments.join("/");
  const upstreamUrl = `${getUpstreamBaseUrl()}/api/v1/${targetPath}${req.nextUrl.search}`;

  try {
    const headers: Record<string, string> = {};
    const contentType = req.headers.get("content-type");
    if (contentType) {
      headers["Content-Type"] = contentType;
    }

    const init: RequestInit = {
      method: req.method,
      headers,
      cache: "no-store",
    };

    if (req.method !== "GET" && req.method !== "HEAD") {
      const bodyText = await req.text();
      if (bodyText) {
        init.body = bodyText;
      }
    }

    const upstreamRes = await fetch(upstreamUrl, init);
    const body = await upstreamRes.text();
    const resContentType =
      upstreamRes.headers.get("content-type") || "application/json; charset=utf-8";

    return new NextResponse(body, {
      status: upstreamRes.status,
      headers: {
        "Content-Type": resContentType,
        "Cache-Control": "no-store, max-age=0",
      },
    });
  } catch (err: any) {
    return NextResponse.json(
      { detail: `Upstream backend proxy error: ${err?.message || "Connection failed"}` },
      { status: 502 }
    );
  }
}

export async function GET(
  req: NextRequest,
  context: { params: { path?: string[] } }
) {
  return proxyRequest(req, context);
}

export async function POST(
  req: NextRequest,
  context: { params: { path?: string[] } }
) {
  return proxyRequest(req, context);
}

export async function PUT(
  req: NextRequest,
  context: { params: { path?: string[] } }
) {
  return proxyRequest(req, context);
}

export async function PATCH(
  req: NextRequest,
  context: { params: { path?: string[] } }
) {
  return proxyRequest(req, context);
}

export async function DELETE(
  req: NextRequest,
  context: { params: { path?: string[] } }
) {
  return proxyRequest(req, context);
}
