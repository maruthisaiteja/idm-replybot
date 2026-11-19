"""Case Matrix Strategies (C1 through C14) for ReplyPilot review responses."""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional
from replypilot_ai.schemas import ClassificationResult, ReplyMode


class CaseCode(str, Enum):
    C1 = "C1"    # 5★ detailed text
    C2 = "C2"    # 5★ / 4★ no text
    C3 = "C3"    # 5★ short text (1-6 words)
    C4 = "C4"    # 4★ mild suggestion
    C5 = "C5"    # 3★ mixed
    C6 = "C6"    # 1-2★ real complaint
    C7 = "C7"    # 1-2★ no text
    C8 = "C8"    # Question asked
    C9 = "C9"    # Non-English / Hinglish / Telugu
    C10 = "C10"  # Names staff member
    C11 = "C11"  # Repeat / regular customer
    C12 = "C12"  # Tenant topic / specific service highlight
    C13 = "C13"  # Abusive / spam / legal threat / suspected fake / competitor -> HOLD
    C14 = "C14"  # Health / safety hazard / third-party mention -> HOLD


@dataclass(frozen=True)
class CaseDefinition:
    case_code: CaseCode
    name: str
    description: str
    target_reply_mode: ReplyMode
    should_hold: bool
    prompt_rules: List[str]


CASE_MATRIX: Dict[CaseCode, CaseDefinition] = {
    CaseCode.C1: CaseDefinition(
        case_code=CaseCode.C1,
        name="5-Star Detailed Praise",
        description="5★ review with detailed feedback mentioning specific items or experiences",
        target_reply_mode="warm_detail",
        should_hold=False,
        prompt_rules=[
            "Echo 1-2 specific details mentioned by the reviewer (e.g. food item, service, atmosphere).",
            "Keep the tone warm, welcoming, and sincere.",
            "Aim for 2 to 3 sentences in length.",
            "Do not sound robotic or use corporate clichés.",
        ],
    ),
    CaseCode.C2: CaseDefinition(
        case_code=CaseCode.C2,
        name="5★/4★ Star Only (No Text)",
        description="Positive rating without written commentary",
        target_reply_mode="short_thanks",
        should_hold=False,
        prompt_rules=[
            "Provide 1-2 short, fresh lines thanking the reviewer for visiting and leaving a rating.",
            "Vary the opener and phrasing to avoid repetition across customers.",
            "Keep total length under 35 words.",
        ],
    ),
    CaseCode.C3: CaseDefinition(
        case_code=CaseCode.C3,
        name="5-Star Short Text (1-6 Words)",
        description="Concise 5★ review like 'Great food!' or 'Loved it'",
        target_reply_mode="short_thanks",
        should_hold=False,
        prompt_rules=[
            "Deliver 1 concise, punchy sentence matching the customer's upbeat energy.",
            "Avoid lengthy paragraphs or unnecessary fluff.",
            "Max 20 words.",
        ],
    ),
    CaseCode.C4: CaseDefinition(
        case_code=CaseCode.C4,
        name="4-Star with Mild Suggestion",
        description="Generally positive review offering constructive suggestions or minor critique",
        target_reply_mode="appreciate_and_improve",
        should_hold=False,
        prompt_rules=[
            "Thank the reviewer for their business and positive comments.",
            "Acknowledge the constructive feedback or minor critique graciously.",
            "Show zero defensiveness; demonstrate that the team listens and refines service.",
            "Length: 2-3 sentences.",
        ],
    ),
    CaseCode.C5: CaseDefinition(
        case_code=CaseCode.C5,
        name="3-Star Mixed Review",
        description="Mixed feedback balancing positive aspects with clear disappointments",
        target_reply_mode="appreciate_and_improve",
        should_hold=False,
        prompt_rules=[
            "Appreciate the positive points highlighted by the customer.",
            "Own the gap honestly where the experience fell short.",
            "Invite them to reach out directly to management to discuss their experience.",
            "Length: 2-3 sentences.",
        ],
    ),
    CaseCode.C6: CaseDefinition(
        case_code=CaseCode.C6,
        name="1-2 Star Real Complaint",
        description="Serious customer complaint regarding delay, quality, pricing, or service",
        target_reply_mode="empathize_and_move_offline",
        should_hold=False,
        prompt_rules=[
            "Express genuine empathy and take full accountability without defensive excuses.",
            "Acknowledge the specific issue they experienced directly.",
            "Move the discussion offline immediately by providing a direct email or phone contact.",
            "Never promise compensation, refunds, or policy changes in a public reply.",
            "Length: 2-3 sentences.",
        ],
    ),
    CaseCode.C7: CaseDefinition(
        case_code=CaseCode.C7,
        name="1-2 Star Star Only (No Text)",
        description="Low star rating without any written explanation",
        target_reply_mode="empathize_and_move_offline",
        should_hold=False,
        prompt_rules=[
            "Keep the reply neutral, polite, and brief (1-2 sentences).",
            "Express regret that their visit did not meet expectations.",
            "Invite them to connect offline via email/phone so the team can learn what happened.",
        ],
    ),
    CaseCode.C8: CaseDefinition(
        case_code=CaseCode.C8,
        name="Customer Question",
        description="Review contains a direct question about hours, pricing, menu, parking, etc.",
        target_reply_mode="answer_question",
        should_hold=False,
        prompt_rules=[
            "Answer the customer's question directly and accurately using Knowledge Base facts.",
            "If the answer is unknown or not in the Knowledge Base, cordially invite them to call/email.",
            "Do not guess or hallucinate store policies.",
        ],
    ),
    CaseCode.C9: CaseDefinition(
        case_code=CaseCode.C9,
        name="Multilingual / Indic / Vernacular",
        description="Review written in Hindi, Telugu, Hinglish, Tenglish, or other language",
        target_reply_mode="warm_detail",
        should_hold=False,
        prompt_rules=[
            "Respond in the exact language and script of the reviewer (Hindi Devanagari, Telugu, or Hinglish Latin).",
            "Maintain cultural warmth and natural conversational phrasing.",
            "Never use machine-like formal translations.",
        ],
    ),
    CaseCode.C10: CaseDefinition(
        case_code=CaseCode.C10,
        name="Staff Member Mention",
        description="Customer mentions a specific employee or team member by name",
        target_reply_mode="warm_detail",
        should_hold=False,
        prompt_rules=[
            "Acknowledge and credit the named staff member warmly.",
            "Mention that their praise will be personally shared with that team member.",
            "Length: 2-3 sentences.",
        ],
    ),
    CaseCode.C11: CaseDefinition(
        case_code=CaseCode.C11,
        name="Repeat / Loyal Customer",
        description="Reviewer signals repeat visits, long-time patron, or neighborhood regular",
        target_reply_mode="warm_detail",
        should_hold=False,
        prompt_rules=[
            "Acknowledge and celebrate their ongoing relationship and continued patronage.",
            "Express appreciation for their regular presence and loyalty.",
            "Length: 2-3 sentences.",
        ],
    ),
    CaseCode.C12: CaseDefinition(
        case_code=CaseCode.C12,
        name="Tenant Topic / Service Highlight",
        description="Review highlights a signature specialty, menu item, or service offering",
        target_reply_mode="warm_detail",
        should_hold=False,
        prompt_rules=[
            "Weave in the tenant's signature specialty or core service naturally once.",
            "Reinforce the brand's passion for that particular offering.",
            "Length: 2-3 sentences.",
        ],
    ),
    CaseCode.C13: CaseDefinition(
        case_code=CaseCode.C13,
        name="Abusive / Spam / Legal Threat / Competitor",
        description="High-risk review containing profanity, legal action, advertising, or competitor attacks",
        target_reply_mode="hold",
        should_hold=True,
        prompt_rules=[
            "DO NOT auto-reply.",
            "Flag for immediate human agency review.",
            "Log risk classification reason for audit trail.",
        ],
    ),
    CaseCode.C14: CaseDefinition(
        case_code=CaseCode.C14,
        name="Health / Safety Hazard / Sensitive Mention",
        description="Mentions food poisoning, medical injury, safety violations, police, or sensitive topics",
        target_reply_mode="hold",
        should_hold=True,
        prompt_rules=[
            "DO NOT auto-reply.",
            "Route immediately to emergency human queue.",
            "Provide offline escalation details.",
        ],
    ),
}


def resolve_case(
    classification: ClassificationResult,
    review_text: str = "",
    star_rating: int = 5,
) -> CaseCode:
    """
    Map classification metadata and review text to the canonical C1-C14 case matrix code.
    Risk flags take precedence, followed by questions, language, staff/repeat signals, and rating/length.
    """
    text = (review_text or "").strip()
    words = text.split()

    # 1. Critical Hazards (C14)
    if classification.risk_flag == "needs_human":
        return CaseCode.C14

    hazard_keywords = [
        "hospital", "emergency room", "er visit", "doctor", "food poison", "poisoning", "vomit",
        "sick", "allergy", "anaphylaxis", "needle", "police", "injury", "blood"
    ]
    text_lower = text.lower()
    has_hazard = any(hk in text_lower for hk in hazard_keywords)
    if has_hazard and classification.rating_band == "1-2":
        return CaseCode.C14

    # 2. Risk Flags (C13)
    if classification.risk_flag in ["abusive", "legal_threat", "spam", "suspected_fake", "competitor"]:
        return CaseCode.C13

    # 3. Direct Question (C8)
    if classification.has_question or "?" in text:
        return CaseCode.C8

    # 4. Multilingual / Indic / Non-English (C9)
    if classification.language in ["hi", "te", "hinglish", "tenglish"] or classification.script in ["devanagari", "telugu"]:
        return CaseCode.C9

    # 5. Staff shout-out (C10)
    if classification.mentioned_staff and star_rating >= 4:
        return CaseCode.C10

    # 6. Repeat Customer Signal (C11)
    if classification.repeat_customer_signal and star_rating >= 4:
        return CaseCode.C11

    # 7. Rating-based routing
    if star_rating in [1, 2] or classification.rating_band == "1-2":
        if not text or len(words) == 0:
            return CaseCode.C7
        return CaseCode.C6

    if star_rating == 3 or classification.rating_band == "3":
        return CaseCode.C5

    if star_rating == 4 or classification.rating_band == "4":
        if not text or len(words) == 0:
            return CaseCode.C2
        return CaseCode.C4

    # 5-Star reviews
    if not text or len(words) == 0:
        return CaseCode.C2

    if len(words) <= 6 or classification.text_length == "short":
        return CaseCode.C3

    # Detailed 5-star
    return CaseCode.C1


def get_case_prompt_instructions(case_code: CaseCode) -> str:
    """Return prompt guidelines for the resolved case code."""
    case_def = CASE_MATRIX.get(case_code, CASE_MATRIX[CaseCode.C1])
    lines = [f"### Case Strategy: {case_def.case_code.value} - {case_def.name}"]
    lines.append(f"Description: {case_def.description}")
    lines.append("Guidelines:")
    for rule in case_def.prompt_rules:
        lines.append(f"- {rule}")
    return "\n".join(lines)
