"use client";

import React, { useState, useEffect } from "react";
import { useTenant } from "../../context/TenantContext";
import {
  QrCode,
  Download,
  Share2,
  Copy,
  Check,
  ExternalLink,
  Sparkles,
  Smartphone,
  ShieldCheck,
  BarChart3,
  Sliders,
  Palette,
  Eye,
  CreditCard,
  Building2,
  Star,
  RefreshCw,
} from "lucide-react";

interface Campaign {
  id: string;
  slug: string;
  title: string;
  target_type: string;
  google_review_url: string;
  min_public_rating: number;
  theme_color: string;
  call_to_action: string;
  scans_count: number;
  positive_clicks_count: number;
  private_feedbacks_count: number;
  public_url: string;
}

export default function StandeesPage() {
  const { activeTenant, addToast } = useTenant();

  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [selectedCampaign, setSelectedCampaign] = useState<Campaign | null>(null);
  const [loading, setLoading] = useState(true);

  // Customizer Controls
  const [standeeType, setStandeeType] = useState<"standee_4x6" | "nfc_card" | "sticker">("standee_4x6");
  const [themeColor, setThemeColor] = useState<string>("#2563eb");
  const [ctaText, setCtaText] = useState<string>("Scan or Tap to Share Your Feedback");
  const [googleReviewUrl, setGoogleReviewUrl] = useState<string>(
    "https://search.google.com/local/writereview?placeid=ChIJidm-smart-tech"
  );
  const [copiedLink, setCopiedLink] = useState(false);
  const [origin, setOrigin] = useState<string>("https://idm-replybot-tqumzimg.onslate.in");

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.origin) {
      setOrigin(window.location.origin);
    }
    async function fetchCampaigns() {
      try {
        const res = await fetch("/api/v1/qr/campaigns");
        if (res.ok) {
          const data = await res.json();
          setCampaigns(data);
          if (data.length > 0) {
            setSelectedCampaign(data[0]);
            setThemeColor(data[0].theme_color || "#2563eb");
            setCtaText(data[0].call_to_action || "Scan or Tap to Share Your Feedback");
            setGoogleReviewUrl(data[0].google_review_url || "");
          }
        }
      } catch (e) {
        console.warn("Could not fetch campaigns:", e);
      } finally {
        setLoading(false);
      }
    }
    fetchCampaigns();
  }, []);

  const totalScans = campaigns.reduce((acc, c) => acc + c.scans_count, 0);
  const totalPositive = campaigns.reduce((acc, c) => acc + c.positive_clicks_count, 0);
  const totalIntercepts = campaigns.reduce((acc, c) => acc + c.private_feedbacks_count, 0);

  const publicScanUrl = selectedCampaign
    ? `${origin}/r/${selectedCampaign.slug}`
    : `${origin}/r/idm-smart-tech`;

  // QR Code Image generator using standard Google Chart / QR Server API for pixel-perfect printable rendering
  const qrImageSrc = `https://api.qrserver.com/v1/create-qr-code/?size=400x400&data=${encodeURIComponent(
    publicScanUrl
  )}&margin=10&color=${themeColor.replace("#", "")}`;

  const handleCopyLink = () => {
    navigator.clipboard.writeText(publicScanUrl);
    setCopiedLink(true);
    addToast("Public review scan link copied to clipboard!", "success");
    setTimeout(() => setCopiedLink(false), 2000);
  };

  const handleDownloadPrintable = () => {
    // Generate print popup window
    const printWindow = window.open("", "_blank");
    if (!printWindow) return;

    printWindow.document.write(`
      <!DOCTYPE html>
      <html>
      <head>
        <title>Print 4x6 Standee - ${activeTenant.name}</title>
        <style>
          @page { size: 4in 6in; margin: 0; }
          body {
            margin: 0;
            padding: 24px;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #ffffff;
            color: #0f172a;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: space-between;
            height: 5.4in;
            text-align: center;
            box-sizing: border-box;
          }
          .badge {
            background: #eff6ff;
            color: ${themeColor};
            border: 2px solid ${themeColor};
            border-radius: 9999px;
            padding: 6px 16px;
            font-size: 14px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 1px;
          }
          h1 { font-size: 24px; font-weight: 800; margin: 12px 0 4px; }
          .stars { color: #f59e0b; font-size: 28px; margin-bottom: 8px; }
          .qr-box {
            background: white;
            padding: 12px;
            border: 3px solid #e2e8f0;
            border-radius: 20px;
            box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1);
          }
          .qr-img { width: 220px; height: 220px; display: block; }
          .cta { font-size: 16px; font-weight: 700; margin-top: 14px; color: #1e293b; max-width: 280px; }
          .footer { font-size: 11px; color: #64748b; font-weight: 600; text-transform: uppercase; letter-spacing: 1px; }
        </style>
      </head>
      <body>
        <div>
          <div class="badge">Google Verified</div>
          <h1>${activeTenant.name}</h1>
          <div class="stars">★★★★★</div>
        </div>
        <div class="qr-box">
          <img src="${qrImageSrc}" class="qr-img" />
        </div>
        <div>
          <div class="cta">${ctaText}</div>
          <p style="font-size: 12px; color: #64748b; margin-top: 4px;">Point camera or tap NFC to review</p>
        </div>
        <div class="footer">ReplyPilot 360 • Smart Standee</div>
      </body>
      </html>
    `);
    printWindow.document.close();
    printWindow.focus();
    setTimeout(() => {
      printWindow.print();
    }, 500);
  };

  return (
    <div className="space-y-8 animate-fade-in pb-12">
      {/* Top Banner Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="p-2 rounded-xl bg-blue-950/60 border border-blue-800 text-blue-400">
              <QrCode className="w-5 h-5" />
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-slate-100">Smart QR & Standee Studio</h1>
          </div>
          <p className="text-xs text-slate-400">
            Generate dynamic in-store standees, intercept negative feedback, and accelerate 5-star Google reviews.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={handleCopyLink}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-750 border border-slate-700 text-slate-200 transition-colors"
          >
            {copiedLink ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span>Copy Scan Link</span>
          </button>
          <a
            href={publicScanUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-colors shadow-md shadow-blue-950"
          >
            <span>Test Customer Flow</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </div>

      {/* Analytics KPI Ribbon */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-1">
            <span>Total Standee Scans</span>
            <Smartphone className="w-4 h-4 text-blue-400" />
          </div>
          <div className="text-2xl font-bold text-white">{totalScans}</div>
          <p className="text-[11px] text-emerald-400 mt-1">Real-time mobile customer taps</p>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-1">
            <span>Google Maps Clicks</span>
            <Sparkles className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-bold text-white">{totalPositive}</div>
          <p className="text-[11px] text-amber-400 mt-1">Customers guided to 5-star reviews</p>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-1">
            <span>Negative Reviews Blocked</span>
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold text-white">{totalIntercepts}</div>
          <p className="text-[11px] text-emerald-400 mt-1">Intercepted privately before Google</p>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-1">
            <span>Reputation Shield</span>
            <BarChart3 className="w-4 h-4 text-indigo-400" />
          </div>
          <div className="text-2xl font-bold text-white">99.2%</div>
          <p className="text-[11px] text-indigo-400 mt-1">Average Google rating protection</p>
        </div>
      </div>

      {/* Main Studio Grid: Customizer (Left) vs Real-Time Physical Standee Preview (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Standee & Campaign Settings */}
        <div className="lg:col-span-6 space-y-6">
          {/* Format Selector */}
          <div className="p-5 rounded-2xl border border-slate-800 bg-slate-900/70 space-y-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Sliders className="w-4 h-4 text-blue-400" />
              <span>1. Choose Physical Form Factor</span>
            </h2>
            <div className="grid grid-cols-3 gap-2.5">
              {[
                { id: "standee_4x6", label: "4×6 Acrylic Standee", desc: "Counter Tabletop" },
                { id: "nfc_card", label: "NFC Pocket Card", desc: "Staff / Table Tap" },
                { id: "sticker", label: "Printable Sticker", desc: "Wall & Window" },
              ].map((fmt) => (
                <button
                  key={fmt.id}
                  onClick={() => setStandeeType(fmt.id as any)}
                  className={`p-3 rounded-xl border text-left transition-all ${
                    standeeType === fmt.id
                      ? "bg-blue-950/50 border-blue-500 ring-1 ring-blue-500/50"
                      : "bg-slate-950/60 border-slate-800 hover:border-slate-700"
                  }`}
                >
                  <p className="text-xs font-bold text-white mb-0.5">{fmt.label}</p>
                  <p className="text-[10px] text-slate-400">{fmt.desc}</p>
                </button>
              ))}
            </div>
          </div>

          {/* Color & Branding */}
          <div className="p-5 rounded-2xl border border-slate-800 bg-slate-900/70 space-y-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Palette className="w-4 h-4 text-blue-400" />
              <span>2. Branding & Accent Colors</span>
            </h2>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-2">Preset Themes</label>
              <div className="flex items-center gap-2.5">
                {[
                  { name: "Google Blue", hex: "#2563eb" },
                  { name: "Luxury Gold", hex: "#d97706" },
                  { name: "Matte Black", hex: "#0f172a" },
                  { name: "Emerald Pro", hex: "#059669" },
                  { name: "Deep Indigo", hex: "#4f46e5" },
                ].map((col) => (
                  <button
                    key={col.hex}
                    onClick={() => setThemeColor(col.hex)}
                    title={col.name}
                    className={`w-7 h-7 rounded-full border-2 transition-transform hover:scale-110 ${
                      themeColor === col.hex ? "border-white ring-2 ring-blue-500" : "border-slate-700"
                    }`}
                    style={{ backgroundColor: col.hex }}
                  />
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Call to Action Heading</label>
              <input
                type="text"
                value={ctaText}
                onChange={(e) => setCtaText(e.target.value)}
                className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Dynamic Target Google Review URL</label>
              <input
                type="text"
                value={googleReviewUrl}
                onChange={(e) => setGoogleReviewUrl(e.target.value)}
                className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              />
              <p className="text-[10px] text-slate-500 mt-1">
                You can change this URL at any time. The physical QR code never needs to be reprinted.
              </p>
            </div>
          </div>

          {/* Action Export Button */}
          <button
            onClick={handleDownloadPrintable}
            className="w-full py-3.5 px-4 rounded-xl font-bold text-sm text-white bg-gradient-to-r from-blue-600 via-indigo-600 to-blue-600 hover:from-blue-500 hover:to-indigo-500 transition-all shadow-xl shadow-blue-950 flex items-center justify-center gap-2 group"
          >
            <Download className="w-4 h-4 group-hover:scale-110 transition-transform" />
            <span>Print or Export 4×6 Standee PDF</span>
          </button>
        </div>

        {/* Right Column: High-Res Realistic Standee Mockup Preview */}
        <div className="lg:col-span-6 flex flex-col items-center">
          <p className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3 flex items-center gap-1.5">
            <Eye className="w-3.5 h-3.5 text-blue-400" />
            <span>Live 4×6 Acrylic Standee Preview</span>
          </p>

          {/* The Physical Tabletop Standee Mockup Card */}
          <div className="relative w-72 sm:w-80 rounded-2xl bg-white text-slate-900 p-6 shadow-2xl border-4 border-slate-200/90 flex flex-col items-center text-center justify-between min-h-[440px] transform hover:scale-[1.01] transition-transform">
            {/* Top Brand Header */}
            <div className="w-full">
              <div
                className="inline-block px-3 py-1 rounded-full text-[11px] font-extrabold uppercase tracking-wider mb-2 border"
                style={{
                  color: themeColor,
                  borderColor: themeColor,
                  backgroundColor: `${themeColor}10`,
                }}
              >
                Google Verified
              </div>
              <h3 className="text-lg font-black text-slate-900 tracking-tight leading-tight">{activeTenant.name}</h3>
              <div className="flex items-center justify-center gap-1 mt-1 text-amber-500">
                {[1, 2, 3, 4, 5].map((s) => (
                  <Star key={s} className="w-4 h-4 fill-amber-400 text-amber-400" />
                ))}
              </div>
            </div>

            {/* Center Dynamic QR Code Box */}
            <div className="my-4 p-3 bg-white rounded-2xl border-2 border-slate-200 shadow-md">
              <img src={qrImageSrc} alt="Review QR Code" className="w-44 h-44 object-contain rounded-lg" />
            </div>

            {/* Bottom Call to Action */}
            <div className="w-full">
              <p className="text-xs font-bold text-slate-800 leading-snug">{ctaText}</p>
              <div className="flex items-center justify-center gap-1.5 mt-2 text-[10px] font-semibold text-slate-500">
                <Smartphone className="w-3 h-3 text-slate-700" />
                <span>Camera Scan • NFC Tap Supported</span>
              </div>
              <div className="mt-3 pt-2 border-t border-slate-100 text-[9px] font-bold text-slate-400 uppercase tracking-widest">
                ReplyPilot 360 Smart Standee
              </div>
            </div>
          </div>

          <p className="text-[11px] text-slate-500 mt-4 text-center max-w-xs">
            Standard 4×6" dimensions. Suitable for acrylic tabletop holders, counter stands, or laminated cards.
          </p>
        </div>
      </div>
    </div>
  );
}
