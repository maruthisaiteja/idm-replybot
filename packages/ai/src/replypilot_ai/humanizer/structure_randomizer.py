"""Structure randomizer for injecting stylistic variety and prohibiting opener repetition."""

import random
from typing import List, Optional, Sequence
from replypilot_ai.schemas import StructurePlan

OPENER_STYLES = [
    "name_first",
    "reaction_first",
    "short_one_liner",
    "gratitude_led",
    "detail_led",
    "question_led",
]

LENGTH_TARGETS = ["concise", "balanced", "detailed"]
SIGN_OFF_CHOICES = ["none", "first_name_only", "team_name", "warm_signoff"]
EMOJI_POLICIES = ["none", "minimal"]


def normalize_opener_prefix(opener: str, word_count: int = 4) -> str:
    """Normalize first N words for repetition checking."""
    words = [w.strip().lower() for w in opener.replace(",", " ").replace(".", " ").split() if w.strip()]
    return " ".join(words[:word_count])


def sample_structure_plan(
    recent_openers: Optional[Sequence[str]] = None,
    preferred_tone: str = "warm, authentic",
    allow_emoji: bool = False,
    reviewer_name: Optional[str] = None,
    business_name: Optional[str] = None,
) -> StructurePlan:
    """
    Sample a distinct structure plan while strictly ensuring the opener does NOT
    repeat any opener present in recent replies for that tenant.
    """
    recent = list(recent_openers or [])[-50:]
    recent_prefixes = {normalize_opener_prefix(op) for op in recent if op}

    # First name extraction
    first_name = reviewer_name.split()[0].title() if reviewer_name and reviewer_name.strip() else None

    # Opener candidate templates keyed by style
    style_templates = {
        "name_first": [
            f"Hi {first_name}," if first_name else "Hello there,",
            f"Hey {first_name}," if first_name else "Hey there,",
            f"{first_name}, thanks for stopping by!" if first_name else "Thanks for coming by!",
            f"Good to hear from you, {first_name}." if first_name else "Good to hear from you.",
            f"Hello {first_name}," if first_name else "Greetings,",
            f"{first_name}, appreciate you reaching out!" if first_name else "Appreciate you reaching out!",
            f"Warm welcome, {first_name}." if first_name else "Warm welcome to our business.",
            f"{first_name}, thank you for dropping by." if first_name else "Thank you for dropping by.",
            f"Always a pleasure, {first_name}." if first_name else "Always a pleasure having you.",
            f"Great connecting with you, {first_name}!" if first_name else "Great connecting with you!",
            f"{first_name}, so nice to receive your note." if first_name else "So nice to receive your note.",
            f"Thanks for dining with us, {first_name}." if first_name else "Thanks for dining with us.",
        ],
        "reaction_first": [
            f"{first_name}, so glad to hear this!" if first_name else "So glad to hear this!",
            f"{first_name}, love hearing this feedback!" if first_name else "Love hearing this feedback!",
            f"{first_name}, wonderful to see this review!" if first_name else "Wonderful to see this review!",
            f"{first_name}, hearing this made our day!" if first_name else "Hearing this made our day!",
            f"{first_name}, reading this brought big smiles to our team!" if first_name else "Reading this brought big smiles to our team!",
            f"{first_name}, what fantastic news to wake up to!" if first_name else "What fantastic news to wake up to!",
            f"{first_name}, this feedback made our entire afternoon!" if first_name else "This feedback made our entire afternoon!",
            f"{first_name}, always thrilling to receive comments like this!" if first_name else "Always thrilling to receive comments like this!",
            f"{first_name}, such a joy reading your experience!" if first_name else "Such a joy reading your experience!",
            f"{first_name}, thrilled that your visit went so well!" if first_name else "Thrilled that your visit went so well!",
            f"{first_name}, we are thrilled with this review!" if first_name else "We are thrilled with this review!",
            f"{first_name}, smiles all around after reading your thoughts!" if first_name else "Smiles all around after reading your thoughts!",
        ],
        "short_one_liner": [
            f"{first_name}, really appreciate your visit today." if first_name else "Really appreciate your visit today.",
            f"{first_name}, thanks for spending your time with us." if first_name else "Thanks for spending your time with us.",
            f"{first_name}, honored by your review and support." if first_name else "Honored by your review and support.",
            f"{first_name}, genuinely grateful for your support." if first_name else "Genuinely grateful for your support.",
            f"{first_name}, much obliged for the kind shoutout." if first_name else "Much obliged for the kind shoutout.",
            f"{first_name}, heartfelt gratitude for stopping by." if first_name else "Heartfelt gratitude for stopping by.",
            f"{first_name}, big thanks for spending your afternoon with us." if first_name else "Big thanks for spending your afternoon with us.",
            f"{first_name}, we are truly grateful for your business." if first_name else "We are truly grateful for your business.",
            f"{first_name}, thank you for dining with us." if first_name else "Thank you for dining with us.",
            f"{first_name}, deeply appreciate you sharing this review." if first_name else "Deeply appreciate you sharing this review.",
            f"{first_name}, glad you dropped in today." if first_name else "Glad you dropped in today.",
            f"{first_name}, always happy to welcome guests like you." if first_name else "Always happy to welcome guests like you.",
        ],
        "gratitude_led": [
            f"{first_name}, big thanks for the kind words." if first_name else "Big thanks for the kind words.",
            f"{first_name}, appreciate you sharing your experience." if first_name else "Appreciate you sharing your experience.",
            f"{first_name}, grateful for your thoughtful support." if first_name else "Grateful for your thoughtful support.",
            f"{first_name}, huge thanks for taking a moment to write." if first_name else "Huge thanks for taking a moment to write.",
            f"{first_name}, thank you for the wonderful feedback." if first_name else "Thank you for the wonderful feedback.",
            f"{first_name}, so thankful for guests like you." if first_name else "So thankful for guests like you.",
            f"{first_name}, we truly appreciate your encouragement." if first_name else "We truly appreciate your encouragement.",
            f"{first_name}, many thanks for highlighting your visit." if first_name else "Many thanks for highlighting your visit.",
            f"{first_name}, sincere thanks for your patronage." if first_name else "Sincere thanks for your patronage.",
            f"{first_name}, thank you for taking time to share your perspective." if first_name else "Thank you for taking time to share your perspective.",
            f"{first_name}, we value your wonderful comments." if first_name else "We value your wonderful comments.",
            f"{first_name}, tremendous thanks for your generous review." if first_name else "Tremendous thanks for your generous review.",
        ],
        "detail_led": [
            f"{first_name}, we put a lot of care into what we do," if first_name else "We put a lot of care into what we do,",
            f"{first_name}, nothing beats hearing that your visit was a success," if first_name else "Nothing beats hearing that your visit was a success,",
            f"{first_name}, it is always rewarding to know the experience resonated," if first_name else "It is always rewarding to know the experience resonated,",
            f"{first_name}, our kitchen pours genuine passion into every plate," if first_name else "Our kitchen pours genuine passion into every plate,",
            f"{first_name}, crafting great experiences is our core focus," if first_name else "Crafting great experiences is our core focus,",
            f"{first_name}, seeing our hospitality connect with guests is pure joy," if first_name else "Seeing our hospitality connect with guests is pure joy,",
            f"{first_name}, every member of our team aims for excellence," if first_name else "Every member of our team aims for excellence,",
            f"{first_name}, our entire crew takes pride in fresh quality," if first_name else "Our entire crew takes pride in fresh quality,",
            f"{first_name}, delivering standout dining is what drives us each day," if first_name else "Delivering standout dining is what drives us each day,",
            f"{first_name}, we pride ourselves on genuine neighborly service," if first_name else "We pride ourselves on genuine neighborly service,",
            f"{first_name}, providing thoughtful service means everything to us," if first_name else "Providing thoughtful service means everything to us,",
            f"{first_name}, striving for memorable hospitality is what we love," if first_name else "Striving for memorable hospitality is what we love,",
        ],
        "question_led": [
            f"{first_name}, did someone mention an awesome visit?" if first_name else "Did someone mention an awesome visit?",
            f"{first_name}, looking for great service and hospitality?" if first_name else "Looking for great service and hospitality?",
            f"{first_name}, could not have asked for better feedback," if first_name else "Could not have asked for better feedback,",
            f"{first_name}, is there anything better than happy guests?" if first_name else "Is there anything better than happy guests?",
            f"{first_name}, who does not love a stellar dining trip?" if first_name else "Who does not love a stellar dining trip?",
            f"{first_name}, wondering if our team saw your review?" if first_name else "Wondering if our team saw your review?",
            f"{first_name}, ready for another fantastic experience?" if first_name else "Ready for another fantastic experience?",
            f"{first_name}, what could be better than reading this?" if first_name else "What could be better than reading this?",
            f"{first_name}, can you believe how fast time flies when having fun?" if first_name else "Can you believe how fast time flies when having fun?",
            f"{first_name}, craving another wonderful gathering?" if first_name else "Craving another wonderful gathering?",
            f"{first_name}, did our team make a great impression?" if first_name else "Did our team make a great impression?",
            f"{first_name}, looking forward to more great times ahead?" if first_name else "Looking forward to more great times ahead?",
        ],
    }

    # Identify recently used styles by checking recent prefixes
    available_styles = list(OPENER_STYLES)
    random.shuffle(available_styles)

    selected_style = None
    selected_opener_text = None

    for style in available_styles:
        candidates = style_templates.get(style, [])
        for candidate in candidates:
            cand_prefix = normalize_opener_prefix(candidate)
            # Ensure cand_prefix does not match any recent prefix
            if cand_prefix not in recent_prefixes:
                selected_style = style
                selected_opener_text = candidate
                break
        if selected_style:
            break

    # Fallback if all overlapped (highly unlikely with diverse templates)
    if not selected_style:
        selected_style = random.choice(available_styles)
        selected_opener_text = random.choice(style_templates[selected_style])

    length_target = random.choice(LENGTH_TARGETS)
    sign_off = random.choice(SIGN_OFF_CHOICES)
    emoji_policy = "minimal" if (allow_emoji and random.random() < 0.4) else "none"

    return StructurePlan(
        opener_style=selected_style,  # type: ignore[arg-type]
        opener_text=selected_opener_text,
        length_target=length_target,  # type: ignore[arg-type]
        sign_off_choice=sign_off,     # type: ignore[arg-type]
        emoji_policy=emoji_policy,    # type: ignore[arg-type]
        tone=preferred_tone,
    )
