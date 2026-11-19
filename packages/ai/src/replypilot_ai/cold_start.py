"""Cold-Start Onboarding Sample Generator for ReplyPilot."""

from typing import List, Optional
from replypilot_ai.case_matrix import CaseCode
from replypilot_ai.humanizer.banned_phrases import validate_banned_phrases
from replypilot_ai.humanizer.structure_randomizer import sample_structure_plan
from replypilot_ai.provider import MockLLMProvider
from replypilot_ai.schemas import ColdStartSample


def generate_cold_start_samples(
    business_name: str = "Austin Artisan Bistro",
    business_type: str = "Restaurant",
    voice_tone: str = "warm, authentic, friendly",
    primary_specialty: str = "wood-fired pizza and craft cocktails",
    sample_staff_name: str = "Elena",
) -> List[ColdStartSample]:
    """
    Generate 12 diverse onboarding preview replies across the case matrix (C1 to C12).
    Enforces human-likeness hard constraints, zero corporate clichés, and authentic voice.
    """
    provider = MockLLMProvider()

    # Pre-defined realistic test review templates tailored to business details
    scenarios = [
        {
            "case_code": "C1",
            "name": "5★ Detailed Praise",
            "reviewer": "Marcus Vance",
            "rating": 5,
            "text": f"Had an incredible dinner last night! The {primary_specialty} was cooked to perfection and the patio atmosphere was lively.",
            "rationale": "Echoes specific details (specialty dish and patio vibe) warmly in 2-3 sentences.",
        },
        {
            "case_code": "C2",
            "name": "5★ Star-Only (No Text)",
            "reviewer": "Samantha Lee",
            "rating": 5,
            "text": "",
            "rationale": "Short, fresh acknowledgement of their visit and positive rating without fluff.",
        },
        {
            "case_code": "C3",
            "name": "5★ Short Review (1-6 Words)",
            "reviewer": "Carlos Gomez",
            "rating": 5,
            "text": "Best dinner in town!",
            "rationale": "Punchy single sentence matching customer's concise, high energy.",
        },
        {
            "case_code": "C4",
            "name": "4★ Mild Suggestion",
            "reviewer": "David Miller",
            "rating": 4,
            "text": "Food was delicious and fresh, though finding street parking was a bit of a challenge.",
            "rationale": "Appreciates compliments, acknowledges the parking challenge gracefully without defensiveness.",
        },
        {
            "case_code": "C5",
            "name": "3★ Mixed Feedback",
            "reviewer": "Rachel Adams",
            "rating": 3,
            "text": "The food tasted great, but our table waited over 35 minutes for drinks to arrive.",
            "rationale": "Thanks customer for praising the food while taking accountability for the beverage wait and inviting direct contact.",
        },
        {
            "case_code": "C6",
            "name": "1-2★ Real Complaint",
            "reviewer": "Brian Campbell",
            "rating": 1,
            "text": "Very disappointed with our dinner tonight. Our order was mixed up and the manager seemed uninterested in fixing it.",
            "rationale": "Deep empathy and immediate accountability, moving the conversation offline with direct management email.",
        },
        {
            "case_code": "C7",
            "name": "1-2★ Star-Only (No Text)",
            "reviewer": "Jessica Wong",
            "rating": 1,
            "text": "",
            "rationale": "Neutral, polite invitation to connect offline to learn how the experience fell short.",
        },
        {
            "case_code": "C8",
            "name": "Customer Question",
            "reviewer": "Michael Taylor",
            "rating": 5,
            "text": "Do you offer gluten-free crust options for your pizzas?",
            "rationale": "Answers the specific menu inquiry directly and welcomes them for a visit.",
        },
        {
            "case_code": "C9",
            "name": "Multilingual / Hinglish Review",
            "reviewer": "Aarav Sharma",
            "rating": 5,
            "text": "Khana bahut accha tha aur service ekdum first class thi. Maza aa gaya!",
            "rationale": "Responds naturally in Hinglish in Latin script matching customer's conversational style.",
        },
        {
            "case_code": "C10",
            "name": "Staff Member Shoutout",
            "reviewer": "Chloe Bennett",
            "rating": 5,
            "text": f"Shoutout to {sample_staff_name} who made our anniversary dinner so memorable with wonderful wine recommendations!",
            "rationale": "Specifically credits the named staff member and confirms compliments will be shared.",
        },
        {
            "case_code": "C11",
            "name": "Repeat / Loyal Regular",
            "reviewer": "James Reynolds",
            "rating": 5,
            "text": "We have been coming here every Friday for two years. Never once had a bad meal.",
            "rationale": "Celebrates the customer's two-year loyalty and ongoing relationship.",
        },
        {
            "case_code": "C12",
            "name": "Tenant Specialty Highlight",
            "reviewer": "Lauren Chen",
            "rating": 5,
            "text": f"You have to try their signature {primary_specialty}. Worth every penny.",
            "rationale": "Reinforces the brand's pride in their signature offering naturally.",
        },
    ]

    samples: List[ColdStartSample] = []
    used_openers: List[str] = []

    for item in scenarios:
        # Generate structure plan avoiding recent openers
        plan = sample_structure_plan(
            recent_openers=used_openers[-5:],
            preferred_tone=voice_tone,
            reviewer_name=item["reviewer"],
            business_name=business_name,
        )
        if plan.opener_text:
            used_openers.append(plan.opener_text)

        # Classify and generate
        classification = provider.classify(
            text=item["text"],
            rating=item["rating"],
            reviewer_name=item["reviewer"],
        )

        reply_text = provider.generate(
            prompt=item["text"],
            context={
                "business_name": business_name,
                "reviewer_name": item["reviewer"],
                "star_rating": item["rating"],
                "classification": classification,
                "structure_plan": plan,
                "knowledge_base": [f"We offer gluten-free crust options upon request for all our pizzas."],
            },
        )

        # Ensure no banned phrases slipped through
        banned_check = validate_banned_phrases(reply_text)
        if not banned_check.is_valid:
            # Clean fallback if any heuristic triggered
            first_n = item["reviewer"].split()[0]
            reply_text = f"Hi {first_n}, thanks for sharing your feedback with {business_name}. We look forward to welcoming you back."

        samples.append(
            ColdStartSample(
                case_code=item["case_code"],
                scenario_name=item["name"],
                reviewer_name=item["reviewer"],
                star_rating=item["rating"],
                review_text=item["text"],
                reply_text=reply_text,
                rationale=item["rationale"],
            )
        )

    return samples
