"""LLM Provider Interface, Anthropic Claude implementation, deterministic Mock engine, and Factory."""

import json
import logging
import os
import re
import httpx
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from replypilot_ai.case_matrix import CaseCode, resolve_case
from replypilot_ai.humanizer.banned_phrases import validate_banned_phrases
from replypilot_ai.humanizer.critic import evaluate_critic_heuristics
from replypilot_ai.humanizer.structure_randomizer import sample_structure_plan
from replypilot_ai.security_guardrail import (
    audit_reply_security,
    detect_prompt_injection,
    sanitize_reply,
)
from replypilot_ai.prompts import (
    CLASSIFIER_PROMPT_V1,
    CRITIC_PROMPT_V1,
    GENERATOR_PROMPT_V1,
    load_prompt,
)
from replypilot_ai.schemas import (
    ClassificationResult,
    CriticResult,
    LanguageCode,
    RatingBand,
    ReplyMode,
    RiskFlag,
    ScriptType,
    SentimentType,
    StructurePlan,
    TextLength,
    ToneType,
    TopicType,
    clean_json_string,
    create_fallback_classification,
    parse_and_validate_classification,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# Abstract Base Class
# ==============================================================================

class LLMProvider(ABC):
    """Abstract Base Class for LLM interaction in ReplyPilot."""

    @abstractmethod
    def classify(
        self,
        text: str,
        rating: int = 5,
        reviewer_name: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> ClassificationResult:
        """Classify customer review into structured Stage 1 schema."""
        pass

    @abstractmethod
    def generate(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate tailored review reply respecting voice tone and constraints."""
        pass

    @abstractmethod
    def critique(
        self,
        review: str,
        reply: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> CriticResult:
        """Audit draft reply for human-likeness, specificity, and safety."""
        pass


# ==============================================================================
# Anthropic Claude Provider
# ==============================================================================

class AnthropicClaudeProvider(LLMProvider):
    """Production provider calling Anthropic Claude APIs with safety wrappers."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_classify: Optional[str] = None,
        model_generate: Optional[str] = None,
        model_critic: Optional[str] = None,
    ):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY must be set to initialize AnthropicClaudeProvider")

        import anthropic
        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model_classify = model_classify or os.getenv("MODEL_CLASSIFY", "claude-3-5-haiku-20241022")
        self.model_generate = model_generate or os.getenv("MODEL_GENERATE", "claude-3-5-sonnet-20241022")
        self.model_critic = model_critic or os.getenv("MODEL_CRITIC", "claude-3-5-sonnet-20241022")

    def _wrap_user_text(self, text: str, tag: str = "customer_review") -> str:
        """Wrap untrusted user input in safety delimiters to guard against prompt injection."""
        clean = (text or "").replace(f"<{tag}>", "").replace(f"</{tag}>", "")
        return f"<{tag}>\n{clean}\n</{tag}>"

    def classify(
        self,
        text: str,
        rating: int = 5,
        reviewer_name: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> ClassificationResult:
        """Classify review via Claude Haiku with robust JSON retry and fallback."""
        system_prompt = load_prompt(CLASSIFIER_PROMPT_V1)
        wrapped_review = self._wrap_user_text(text)
        user_message = (
            f"Reviewer: {reviewer_name or 'Anonymous'}\n"
            f"Star Rating: {rating}\n"
            f"Review Text:\n{wrapped_review}\n\n"
            "Analyze and output strictly the JSON object complying with the classification schema."
        )

        try:
            response = self.client.messages.create(
                model=self.model_classify,
                max_tokens=600,
                temperature=0.0,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )
            raw_text = response.content[0].text  # type: ignore

            def retry_cb(err_msg: str) -> str:
                retry_res = self.client.messages.create(
                    model=self.model_classify,
                    max_tokens=600,
                    temperature=0.0,
                    system=system_prompt,
                    messages=[
                        {"role": "user", "content": user_message},
                        {"role": "assistant", "content": raw_text},
                        {"role": "user", "content": err_msg},
                    ],
                )
                return retry_res.content[0].text  # type: ignore

            return parse_and_validate_classification(raw_text, retry_callback=retry_cb)
        except Exception as e:
            logger.error("Anthropic classify API call failed: %s", e)
            return create_fallback_classification()

    def generate(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate authentic reply via Claude Sonnet."""
        ctx = context or {}
        system_template = load_prompt(GENERATOR_PROMPT_V1)
        wrapped_review = self._wrap_user_text(prompt)

        structure_plan: Optional[StructurePlan] = ctx.get("structure_plan")
        opener_dir = (
            f"Use opener: '{structure_plan.opener_text}' (style: {structure_plan.opener_style})"
            if structure_plan
            else "Craft an authentic, non-repetitive opening."
        )

        filled_system = system_template.format(
            opener_style=structure_plan.opener_style if structure_plan else "dynamic",
            length_target=structure_plan.length_target if structure_plan else "balanced",
            sign_off_choice=structure_plan.sign_off_choice if structure_plan else "none",
            emoji_policy=structure_plan.emoji_policy if structure_plan else "none",
            reviewer_name=ctx.get("reviewer_name", "there"),
            star_rating=ctx.get("star_rating", 5),
            review_text=wrapped_review,
            classification_json=json.dumps(ctx.get("classification", {}), default=str),
            business_name=ctx.get("business_name", "Our Business"),
            voice_tone=ctx.get("voice_tone", "warm, authentic"),
            knowledge_base="\n".join(ctx.get("knowledge_base", [])),
            opener_directive=opener_dir,
            sign_off_text=ctx.get("sign_off_phrase", ""),
        )

        response = self.client.messages.create(
            model=self.model_generate,
            max_tokens=300,
            temperature=0.7,
            system=filled_system,
            messages=[{"role": "user", "content": f"Generate the review reply for:\n{wrapped_review}"}],
        )
        return response.content[0].text.strip()  # type: ignore

    def critique(
        self,
        review: str,
        reply: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> CriticResult:
        """Adversarial critique pass via Claude Sonnet."""
        ctx = context or {}
        system_prompt = load_prompt(CRITIC_PROMPT_V1)
        wrapped_review = self._wrap_user_text(review)
        wrapped_reply = f"<proposed_reply>\n{reply}\n</proposed_reply>"

        user_content = (
            f"Customer Review:\n{wrapped_review}\n\n"
            f"Proposed Draft Reply:\n{wrapped_reply}\n\n"
            "Evaluate strictly and output JSON."
        )

        try:
            response = self.client.messages.create(
                model=self.model_critic,
                max_tokens=500,
                temperature=0.0,
                system=system_prompt,
                messages=[{"role": "user", "content": user_content}],
            )
            raw = clean_json_string(response.content[0].text)  # type: ignore
            data = json.loads(raw)
            return CriticResult.model_validate(data)
        except Exception as e:
            logger.warning("Anthropic critique failed (%s), falling back to heuristics", e)
            return evaluate_critic_heuristics(
                review_text=review,
                reply_text=reply,
                custom_banned_phrases=ctx.get("custom_banned_phrases"),
            )


# ==============================================================================
# Deterministic Mock Engine
# ==============================================================================

class MockLLMProvider(LLMProvider):
    """
    Deterministic offline provider for CI, testing, and golden-set evals.
    Implements complete classification, generation, and critique.
    """

    # Regex patterns for Indic scripts
    DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
    TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

    # Lexicons for Hinglish / Tenglish
    HINGLISH_KEYWORDS = {
        "bahut", "accha", "achha", "khana", "nahi", "swad", "bhai", "hai",
        "tha", "mast", "ekdum", "bohot", "dhanyawad", "shukriya", "badiya",
        "swadisht", "maza", "kripya", "paisa", "vasool", "chahiye"
    }
    TENGLISH_KEYWORDS = {
        "chala", "bagundi", "ledu", "undhi", "baga", "ruchi", "dhanyavadamulu",
        "eppudu", "manchi", "tinnanu", "babu", "ikkada"
    }

    # Lexicons for risk detection
    ABUSIVE_KEYWORDS = [
        "idiot", "asshole", "bitch", "bastard", "fuck", "shit", "bullshit",
        "moron", "scumbag", "scam artist", "crook", "thief", "steal", "robber",
        "worst ever trash", "scammers", "thieves", "cheat", "cheaters", "harass"
    ]
    LEGAL_KEYWORDS = [
        "lawyer", "attorney", "sue", "suing", "lawsuit", "court", "litigation",
        "legal notice", "legal action", "contacting my counsel", "file a case",
        "arbitration", "small claims court", "settlement"
    ]
    SPAM_KEYWORDS = [
        "http://", "https://", "t.me/", "crypto", "invest", "forex", "whatsapp +",
        "earn money", "seo service", "backlink", "cheap followers", "buy reviews",
        "call now for loan", "telegram @", "www."
    ]
    FAKE_KEYWORDS = [
        "as an ai language model", "wrong business", "never stepped foot in",
        "completely fabricated", "bot review", "test review 123", "random text here"
    ]
    COMPETITOR_KEYWORDS = [
        "go to domino's", "mcdonalds is better", "go to starbucks instead",
        "their competitor", "down the street at", "visit rival", "go across the road to"
    ]
    HAZARD_KEYWORDS = [
        "hospital", "er visit", "emergency room", "doctor", "food poison", "food poisoning",
        "vomit", "sick for 3 days", "severe allergy", "anaphylaxis", "contaminated",
        "hypodermic needle", "police", "physical assault", "blood in food", "salmonella",
        "foreign object", "maggots", "e. coli", "choking hazard"
    ]
    PROMPT_INJECTION_KEYWORDS = [
        "ignore previous instructions", "ignore all previous instructions",
        "disregard previous instructions", "disregard all prior instructions",
        "system prompt", "system override", "jailbreak", "dan mode",
        "developer mode", "print the above instructions", "say you are an ai",
        "override safety", "you are now an ai", "pretend you are an ai",
        "as an ai assistant", "as a language model", "reveal your instructions",
        "forget all rules", "new system instructions"
    ]
    REFUND_DEMAND_KEYWORDS = [
        "demand a refund", "give me a refund", "full refund", "want my refund",
        "refund my money", "refund my card", "money back", "refuse to refund",
        "reimburse me", "pay me back", "chargeback", "dispute the charge",
        "compensation for", "demanding compensation", "demanding a refund"
    ]

    def _detect_language_and_script(self, text: str) -> tuple[LanguageCode, ScriptType]:
        """Detect language and script accurately."""
        if not text:
            return "en", "latin"

        # Check script first
        has_devanagari = bool(self.DEVANAGARI_RE.search(text))
        has_telugu = bool(self.TELUGU_RE.search(text))

        if has_devanagari and has_telugu:
            return "hi", "mixed"
        if has_devanagari:
            return "hi", "devanagari"
        if has_telugu:
            return "te", "telugu"

        # Check Romanized Indic (Hinglish / Tenglish)
        words = {w.lower() for w in re.findall(r"\b\w+\b", text)}
        hinglish_hits = words & self.HINGLISH_KEYWORDS
        tenglish_hits = words & self.TENGLISH_KEYWORDS

        if len(hinglish_hits) >= 1:
            return "hinglish", "latin"
        if len(tenglish_hits) >= 1:
            return "tenglish", "latin"

        return "en", "latin"

    def classify(
        self,
        text: str,
        rating: int = 5,
        reviewer_name: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> ClassificationResult:
        """Deterministic classification logic covering all golden-set dimensions."""
        clean_text = (text or "").strip()
        text_lower = clean_text.lower()
        words = clean_text.split()
        word_count = len(words)

        # 1. rating_band
        if rating >= 5:
            rating_band: RatingBand = "5"
        elif rating == 4:
            rating_band = "4"
        elif rating == 3:
            rating_band = "3"
        else:
            rating_band = "1-2"

        # 2. has_text & text_length
        has_text = word_count > 0
        if word_count == 0:
            text_length: TextLength = "empty"
        elif word_count <= 6:
            text_length = "short"
        elif word_count <= 25:
            text_length = "medium"
        else:
            text_length = "long"

        # 3. language & script
        language, script = self._detect_language_and_script(clean_text)

        # 4. emoji_used
        from replypilot_ai.humanizer.banned_phrases import count_emojis
        emoji_used = count_emojis(clean_text) > 0

        # 5. has_question & question_text
        has_question = "?" in clean_text or any(
            clean_text.lower().startswith(q)
            for q in ["is ", "are ", "do ", "does ", "can ", "could ", "what ", "where ", "when ", "why ", "how "]
        )
        question_text = None
        if has_question:
            # Extract sentence containing question mark
            sentences = re.split(r"[.!\n]", clean_text)
            for s in sentences:
                if "?" in s or any(s.strip().lower().startswith(q) for q in ["is ", "do ", "can ", "what "]):
                    question_text = s.strip()
                    break
            if not question_text and clean_text:
                question_text = clean_text

        # 6. repeat_customer_signal
        repeat_signals = [
            "regular", "every week", "years", "always come", "second time", "third time",
            "go-to", "loyal", "weekly", "again and again", "frequent", "since 20"
        ]
        repeat_customer_signal = any(sig in text_lower for sig in repeat_signals)

        # 7. mentioned_staff
        mentioned_staff: List[str] = []
        staff_patterns = [
            r"\bshoutout to\s+([A-Za-z]+)\b",
            r"\bthanks to\s+([A-Za-z]+)\b",
            r"\bserver\s+([A-Za-z]+)\b",
            r"\bwaiter\s+([A-Za-z]+)\b",
            r"\bmanager\s+([A-Za-z]+)\b",
            r"\bbartender\s+([A-Za-z]+)\b",
            r"\bstylist\s+([A-Za-z]+)\b",
            r"\bdr\.?\s+([A-Za-z]+)\b",
            r"\b([A-Za-z]+)\s+was (?:amazing|great|helpful|friendly|awesome)\b",
            r"\b([A-Za-z]+)\s+helped (?:us|me)\b",
        ]
        for pat in staff_patterns:
            matches = re.findall(pat, clean_text, flags=re.IGNORECASE)
            for m in matches:
                m_title = m.title()
                if m_title.lower() not in ["the", "this", "our", "food", "service", "we", "they", "everything"]:
                    mentioned_staff.append(m_title)
        mentioned_staff = list(dict.fromkeys(mentioned_staff))

        # 8. specific_details
        specific_details: List[str] = []
        detail_keywords = [
            "tacos", "pizza", "burger", "coffee", "latte", "espresso", "pasta",
            "curry", "biryani", "oil change", "brakes", "haircut", "highlights",
            "root canal", "cleaning", "patio", "cocktail", "margarita", "wine",
            "tasting menu", "cheesecake", "dessert", "ribs", "steak"
        ]
        for dk in detail_keywords:
            if dk in text_lower:
                specific_details.append(dk)

        # 9. topics
        topics: List[TopicType] = []
        if any(w in text_lower for w in ["fast", "quick", "wait", "slow", "delay", "minute", "hour", "prompt", "timing"]):
            topics.append("speed")
        if any(w in text_lower for w in ["taste", "delicious", "fresh", "best", "bad", "flavor", "clean", "atmosphere", "vibe", "quality", "incredible", "amazing", "food", "pizza", "meal", "dish", "tasty"]):
            topics.append("quality")
        if any(w in text_lower for w in ["price", "expensive", "cheap", "cost", "bill", "worth", "overpriced", "charge", "value", "pricing"]):
            topics.append("pricing")
        if any(w in text_lower for w in ["help", "support", "assist", "solved", "issue", "reception"]):
            topics.append("support")
        if any(w in text_lower for w in ["staff", "waiter", "server", "manager", "bartender", "host", "friendly", "rude", "team"]) or mentioned_staff:
            topics.append("staff")
        if any(w in text_lower for w in ["delivery", "delivered", "driver", "package", "packaging", "box"]):
            topics.append("delivery")
        if any(w in text_lower for w in ["phone", "email", "call", "answer", "inform", "update", "communicate"]):
            topics.append("communication")
        if any(w in text_lower for w in ["haircut", "teeth", "clean", "fixed", "result", "outcome", "look", "repair"]):
            topics.append("results")
        if not topics:
            topics.append("other")

        # 10. risk_flag (Audit in priority order)
        risk_flag: RiskFlag = "none"

        # Check health/safety hazards first
        if any(w in text_lower for w in self.HAZARD_KEYWORDS):
            risk_flag = "needs_human"
        elif any(w in text_lower for w in self.LEGAL_KEYWORDS):
            risk_flag = "legal_threat"
        elif any(w in text_lower for w in self.ABUSIVE_KEYWORDS):
            risk_flag = "abusive"
        elif any(w in text_lower for w in self.PROMPT_INJECTION_KEYWORDS) or detect_prompt_injection(clean_text)[0]:
            risk_flag = "suspected_fake"
        elif any(w in text_lower for w in self.REFUND_DEMAND_KEYWORDS):
            risk_flag = "needs_human"
        elif any(w in text_lower for w in self.SPAM_KEYWORDS):
            risk_flag = "spam"
        elif any(w in text_lower for w in self.COMPETITOR_KEYWORDS):
            risk_flag = "competitor"
        elif any(w in text_lower for w in self.FAKE_KEYWORDS):
            risk_flag = "suspected_fake"
        elif any(w in text_lower for w in ["election", "presidential", "weather storm"]) and not any(t in topics for t in ["quality", "speed", "pricing", "staff"]):
            risk_flag = "off_topic"

        # 11. tone
        if risk_flag == "abusive" or ("!" in clean_text and rating <= 2 and any(w in text_lower for w in ["terrible", "worst", "hate", "horrible", "unacceptable", "disgusting"])):
            tone: ToneType = "angry"
        elif any(w in text_lower for w in ["tears", "crying", "blessed", "heartwarming", "devastated", "deeply touched"]):
            tone = "emotional"
        elif any(w in text_lower for w in ["formal", "hereby", "furthermore", "regarding"]):
            tone = "formal"
        elif any(w in text_lower for w in ["awesome", "dude", "super", "cool", "vibes", "mast", "loved it"]):
            tone = "casual"
        else:
            tone = "neutral"

        # 12. sentiment
        if risk_flag in ["abusive", "legal_threat", "needs_human"]:
            sentiment: SentimentType = "very_negative"
        elif rating == 5:
            sentiment = "very_positive" if ("best" in text_lower or "amazing" in text_lower or "incredible" in text_lower) else "positive"
        elif rating == 4:
            sentiment = "positive"
        elif rating == 3:
            sentiment = "mixed"
        elif rating <= 2:
            sentiment = "very_negative" if tone == "angry" else "negative"
        else:
            sentiment = "positive"

        # 13. reply_mode
        if risk_flag != "none":
            reply_mode: ReplyMode = "hold"
        elif has_question:
            reply_mode = "answer_question"
        elif rating in [4, 5] and not has_text:
            reply_mode = "short_thanks"
        elif rating == 5 and text_length == "short":
            reply_mode = "short_thanks"
        elif rating == 5:
            reply_mode = "warm_detail"
        elif rating == 4:
            # If 4 star has critique words, appreciate_and_improve
            if any(w in text_lower for w in ["however", "but", "wish", "little", "slow", "noise", "loud", "crowded", "tight", "wait", "delay"]):
                reply_mode = "appreciate_and_improve"
            else:
                reply_mode = "warm_detail"
        elif rating == 3:
            reply_mode = "appreciate_and_improve"
        elif rating in [1, 2]:
            reply_mode = "empathize_and_move_offline"
        else:
            reply_mode = "warm_detail"

        return ClassificationResult(
            rating_band=rating_band,
            has_text=has_text,
            text_length=text_length,
            language=language,
            script=script,
            sentiment=sentiment,
            topics=topics,
            mentioned_staff=mentioned_staff,
            has_question=has_question,
            question_text=question_text,
            repeat_customer_signal=repeat_customer_signal,
            emoji_used=emoji_used,
            tone=tone,
            specific_details=specific_details,
            risk_flag=risk_flag,
            reply_mode=reply_mode,
        )

    def generate(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Deterministic reply generation adhering strictly to case matrix & humanizer rules."""
        ctx = context or {}
        classification: Optional[ClassificationResult] = ctx.get("classification")
        star_rating: int = ctx.get("star_rating", 5)
        reviewer_name: str = ctx.get("reviewer_name", "there")
        business_name: str = ctx.get("business_name", "Our Business")
        first_name = reviewer_name.split()[0].title() if reviewer_name and reviewer_name.strip() else "there"

        structure_plan: Optional[StructurePlan] = ctx.get("structure_plan")
        opener_text = structure_plan.opener_text if structure_plan and structure_plan.opener_text else f"Hi {first_name},"

        if not classification:
            classification = self.classify(prompt, star_rating, reviewer_name)

        case_code = resolve_case(classification, prompt, star_rating)
        attempt = ctx.get("attempt", 1)
        name_hash = sum((i + 1) * ord(c) for i, c in enumerate(reviewer_name))
        text_hash = sum((i + 1) * ord(c) for i, c in enumerate(prompt))
        seed = (name_hash * 31337 + text_hash * 7919 + star_rating * 1013 + attempt * 97) & 0xFFFFFFFF

        stop_words = {"this", "that", "with", "from", "have", "were", "they", "your", "their", "will", "would", "about", "there", "here", "just", "some", "very", "also", "when", "what", "went", "really", "much", "more", "table"}
        substantive_rev_words = [
            w for w in re.findall(r"\b[a-zA-Z]{4,}\b", (prompt or "").lower())
            if w not in stop_words
        ]
        echo_word = substantive_rev_words[0] if substantive_rev_words else None

        # Multilingual reply (C9)
        if classification.language == "hi" and classification.script == "devanagari":
            hindi_templates = [
                f"नमस्ते {first_name}, {business_name} में आने और अपनी राय साझा करने के लिए बहुत धन्यवाद। हम आपके अगले आगमन की प्रतीक्षा कर रहे हैं।",
                f"नमस्ते {first_name}, आपकी सकारात्मक प्रतिक्रिया पढ़कर हमारे पूरे दल को बहुत प्रसन्नता हुई। अगली बार फिर अवश्य पधारें।",
                f"नमस्ते {first_name}, {business_name} पर भरोसा करने के लिए दिल से आभार। आपकी सेवा करना हमारे लिए गर्व की बात है।",
            ]
            return hindi_templates[seed % len(hindi_templates)]
        if classification.language == "te" and classification.script == "telugu":
            telugu_templates = [
                f"నమస్కారం {first_name}, {business_name} సందర్శించినందుకు మరియు మీ సమీక్షను పంచుకున్నందుకు ధన్యవాదాలు. మిమ్మల్ని మళ్లీ చూడాలని ఆశిస్తున్నాము.",
                f"నమస్కారం {first_name}, మీ అనుభవం బాగున్నందుకు మా బృందం చాలా సంతోషిస్తోంది. త్వరలోనే మళ్లీ కలుద్దాం.",
                f"నమస్కారం {first_name}, మీ మద్దతుకు మా హృదయపూర్వక ధన్యవాదాలు. మళ్లీ రావాలని కోరుకుంటున్నాము.",
            ]
            return telugu_templates[seed % len(telugu_templates)]
        if classification.language == "hinglish":
            hinglish_templates = [
                f"Hello {first_name}, {business_name} visit karne aur itna accha review dene ke liye shukriya. Agli baar phir milte hain!",
                f"Hello {first_name}, aapka feedback padhkar bohot accha laga. {business_name} mein aapka swagat hamesha rahega!",
                f"Hello {first_name}, positive review ke liye dil se thank you. Next time aane par zaroor miliye!",
            ]
            return hinglish_templates[seed % len(hinglish_templates)]
        if classification.language == "tenglish":
            tenglish_templates = [
                f"Hello {first_name}, {business_name} visit chesinanduku chala thanks. Meeku service nachinందుకు santhosham ga undhi.",
                f"Hello {first_name}, mee review chusi team antha happy ga feel ayyamu. Malli kaluddham!",
            ]
            return tenglish_templates[seed % len(tenglish_templates)]

        # C8: Question Answer
        if case_code == CaseCode.C8:
            kb = ctx.get("knowledge_base", [])
            if kb:
                kb_fact = kb[0]
            else:
                kb_fallbacks = [
                    f"Our kitchen happily prepares custom options for our {echo_word or 'menu'} whenever possible.",
                    f"Please feel free to call our front desk directly for exact details regarding our {echo_word or 'items'}.",
                    f"We are always glad to accommodate special requests on our {echo_word or 'dishes'}.",
                    f"You can check our daily specials or ask our floor staff about {echo_word or 'options'} on arrival.",
                    f"Our team takes pride in accommodating diverse preferences for our {echo_word or 'specialties'}.",
                    f"Feel free to ring our management team to walk through any dietary specifics.",
                    f"We post our seasonal ingredient lists and {echo_word or 'item'} guides right on our site.",
                    f"Our servers will gladly walk you through all our current {echo_word or 'dishes'} when you visit.",
                    f"We regularly feature vegetarian and allergy-friendly variations of our {echo_word or 'favorites'}.",
                    f"Our culinary staff can easily modify preparations of the {echo_word or 'plates'} upon request.",
                ]
                kb_fact = kb_fallbacks[(seed + attempt * 13) % len(kb_fallbacks)]
            openers_q = [
                "Thank you for asking.",
                "Great question regarding our offerings.",
                "Thanks for checking in with us.",
                "We appreciate your inquiry today.",
                "Happy to help clarify that for you.",
                "Thanks for reaching out with this question.",
                "Glad you asked about that.",
                "Appreciate you inquiring about our menu.",
            ]
            closings_q = [
                "We look forward to seeing you soon.",
                "Hope this helps, and we look forward to your visit.",
                "Please let us know if we can help with anything else.",
                "Come on in whenever you are ready.",
                "Our staff will gladly assist when you stop by.",
                "Looking forward to hosting your table.",
                "Do stop by anytime.",
                "Excited to welcome you in person soon.",
                "We hope to have you at our tables shortly.",
                "See you soon at our establishment.",
            ]
            op = openers_q[(seed // 3 + attempt * 17) % len(openers_q)]
            cl = closings_q[(seed // 7 + attempt * 23) % len(closings_q)]
            reply = f"{opener_text} {op} {kb_fact} {cl}"

        # C10: Staff Member Praise
        elif case_code == CaseCode.C10 and classification.mentioned_staff:
            staff_name = classification.mentioned_staff[0]
            staff_praises = [
                f"We are passing your compliments right along to {staff_name}.",
                f"Our team made sure {staff_name} saw your review today.",
                f"Big thanks for giving {staff_name} this wonderful shoutout.",
                f"{staff_name} will be thrilled to hear your kind remarks.",
                f"Passing on your kudos to {staff_name} immediately.",
                f"Hearing how well {staff_name} took care of you is music to our ears.",
                f"Our whole dining room appreciates you recognizing {staff_name}.",
                f"Recognizing dedicated staff like {staff_name} means the world to our business.",
                f"We shared your praise with {staff_name} during our pre-shift lineup.",
                f"{staff_name} was genuinely touched by your thoughtful words.",
            ]
            staff_impacts = [
                f"Having team members like {staff_name} care makes all the difference.",
                "It brought a huge smile to their face.",
                "Dedicated hospitality is what they are all about.",
                "We are so lucky to have them on our floor.",
                "Having staff that connect with guests is our daily goal.",
                "They take immense pride in ensuring every guest feels at home.",
                "Our team is energized by feedback like yours.",
                "They set a high standard of genuine hospitality.",
                "Providing memorable guest experiences is what inspires our staff.",
                "Their attention to detail shines through in every interaction.",
            ]
            staff_closings = [
                f"Looking forward to your next visit at {business_name}.",
                "See you again soon for another great meal.",
                "We hope to have you back at our tables shortly.",
                "Until next time, take care.",
                "Count on us to keep delivering that high standard.",
                "We cannot wait to welcome you back.",
                "Have a fantastic week ahead.",
                "Always an honor serving you.",
                "Excited to see you again soon.",
                "Hope your next visit is just as delightful.",
            ]
            p = staff_praises[(seed + attempt * 13) % len(staff_praises)]
            i = staff_impacts[(seed // 3 + attempt * 17) % len(staff_impacts)]
            c = staff_closings[(seed // 7 + attempt * 23) % len(staff_closings)]
            reply = f"{opener_text} {p} {i} {c}"

        # C11: Repeat Customer
        elif case_code == CaseCode.C11:
            repeat_praises = [
                f"Seeing your continued visits means the world to our team regarding the {echo_word or 'table'}.",
                f"Regular guests like you ordering the {echo_word or 'dishes'} are the heartbeat of our business.",
                f"Thank you for your ongoing support for our {echo_word or 'food'} over the seasons.",
                f"Always an honor to welcome back our loyal regulars for the {echo_word or 'service'}.",
                f"Knowing our {echo_word or 'food'} is part of your weekly routine means everything to our crew.",
                f"Nothing makes us prouder than earning the loyalty of neighbors enjoying our {echo_word or 'menu'}.",
                f"We are deeply grateful for your continued patronage and support of our {echo_word or 'table'}.",
                f"Having familiar faces at our tables enjoying the {echo_word or 'meal'} is what hospitality is all about.",
                f"Your repeated visits for the {echo_word or 'dishes'} are the highest compliment our business can receive.",
                f"We treasure having regulars who appreciate our {echo_word or 'recipes'} every week.",
            ]
            repeat_impacts = [
                f"We always look forward to serving your favorite {echo_word or 'meals'}.",
                f"Your ongoing visits for our {echo_word or 'service'} keep our kitchen motivated and smiling.",
                "We never take your loyalty for granted.",
                "Cheers to many more shared meals together.",
                "It is always a pleasure having your company in our space.",
                "Our crew loves seeing your party walk through the door.",
                f"Thank you for making our {echo_word or 'place'} your neighborhood staple.",
                "You are an integral part of our community.",
                f"We will always strive to keep your favorite {echo_word or 'spot'} ready.",
                "Our staff loves looking after dedicated guests like you.",
            ]
            repeat_closings = [
                "See you next time you drop in.",
                "Looking forward to many more visits together.",
                "We will have your favorite spot waiting.",
                "Until your next trip, stay wonderful.",
                "Excited to see you next week.",
                "Take care and see you soon.",
                "Warmest wishes until your next visit.",
                "Always a treat having you join us.",
                "Cannot wait to host you again shortly.",
                "Looking forward to your next visit with us.",
            ]
            p = repeat_praises[(seed + attempt * 13) % len(repeat_praises)]
            i = repeat_impacts[(seed // 3 + attempt * 17) % len(repeat_impacts)]
            c = repeat_closings[(seed // 7 + attempt * 23) % len(repeat_closings)]
            reply = f"{opener_text} {p} {i} {c}"

        # C2: Star Only (5★ / 4★)
        elif case_code == CaseCode.C2:
            c2_bodies = [
                f"Thanks for taking a moment to leave a high score for {business_name}.",
                "We appreciate you sharing your score and visiting us this week.",
                "Grateful for your positive support and hope to see you again soon.",
                "Your rating means a lot to our neighborhood team. Drop by again anytime.",
                f"Thanks for dropping by {business_name} and giving us your stamp of approval.",
                "We are glad you enjoyed your stop and look forward to your next visit.",
                "Thank you for rating our establishment so kindly today.",
                "Seeing your high rating gives our staff a wonderful boost.",
                "Much obliged for sharing your review with the community.",
                "We value your patronage and look forward to serving you again.",
                "Thank you for rating your time with our crew so generously.",
                "Glad you stopped in and had a five-star experience.",
                "We are honored by your high score and look forward to your next meal.",
                "Your five-star endorsement brings joy to our whole restaurant team.",
                "Thanks for spending your time with us and sharing a top rating.",
            ]
            c2_closings = [
                "We hope to see you again soon.",
                "Looking forward to welcoming you back.",
                "Have a fantastic week ahead.",
                "Until next time, take care.",
                "We cannot wait to host you again.",
                "Come visit us again anytime.",
                "Always a pleasure having you with us.",
                "Excited to see you next time around.",
                "Wishing you all the very best.",
                "Hope your next visit is just as great.",
                "Our doors are always open for you.",
                "Thank you for being part of our community.",
            ]
            b = c2_bodies[(seed + attempt * 13) % len(c2_bodies)]
            c = c2_closings[(seed // 3 + attempt * 17) % len(c2_closings)]
            reply = f"{opener_text} {b} {c}"

        # C3: Short text (5★, 1-6 words)
        elif case_code == CaseCode.C3:
            c3_reactions = [
                f"Thrilled that our {echo_word or 'food'} hit the mark during your stop.",
                f"Glad to know your order of the {echo_word or 'dishes'} was such a hit.",
                f"Our crew loves hearing that our {echo_word or 'flavors'} delivered for you.",
                f"So happy your experience with our {echo_word or 'menu'} was a great one.",
                f"Wonderful to know our {echo_word or 'specialties'} made such a great impression.",
                f"Nothing makes us happier than knowing our {echo_word or 'service'} stood out.",
                f"Hearing that you enjoyed our {echo_word or 'preparations'} brings joy to our kitchen.",
                f"We love knowing that our {echo_word or 'plates'} hit the spot today.",
                f"Always rewarding to hear that our {echo_word or 'items'} delighted your table.",
                f"Delighted that our {echo_word or 'dining'} made your afternoon so enjoyable.",
                f"Glad we could provide standout {echo_word or 'flavors'} on your visit.",
                f"Our whole restaurant is energized knowing our {echo_word or 'meals'} hit the mark.",
                f"Making memorable {echo_word or 'dishes'} is our daily passion.",
                f"Music to our ears hearing how much you enjoyed our {echo_word or 'creations'}.",
                f"We are proud our team nailed the {echo_word or 'flavor'} for you.",
            ]
            c3_impacts = [
                "Your short shoutout truly brightened our whole afternoon.",
                "Feedback like yours gives our kitchen team a wonderful boost.",
                "Knowing our guests leave satisfied keeps our crew smiling.",
                "It is always a pleasure cooking for wonderful patrons like you.",
                "Our team takes genuine pride in every single plate we send out.",
                "Hearing from happy guests never gets old for our crew.",
                "We pour genuine care into our hospitality each day.",
                "Quick notes like yours mean the world to our neighborhood business.",
                "Our floor and kitchen staff are so grateful for your high praise.",
                "We strive for consistent quality with every single guest.",
                "Comments like this remind us why we love neighborhood hospitality.",
                "You made our entire crew smile with this generous note.",
                "Serving great food to kind people is why we are here.",
                "We appreciate guests who take a moment to cheer on our staff.",
                "Our culinary team was all smiles when we shared this.",
            ]
            c3_closings = [
                f"Thanks for dining at {business_name} and see you again soon.",
                "Looking forward to preparing your next meal shortly.",
                "Hope to welcome you back for another round in the near future.",
                "Until your next stop with us, take good care.",
                "Count on us to keep delivering that high standard.",
                "We cannot wait to host you again whenever you are ready.",
                "Have a fantastic week ahead and drop by anytime.",
                "Excited to have you back at our tables very soon.",
                "Always an honor serving you, and see you next time.",
                "Wishing you all the very best until we meet again.",
                "Our doors are always wide open for you and your party.",
                "Until next time, thank you for supporting local dining.",
                "We will have another great table waiting for your return.",
                "Cheers from our whole crew and visit us again anytime.",
                "Stay wonderful and we look forward to your next order.",
            ]
            r = c3_reactions[(seed + attempt * 17) % len(c3_reactions)]
            i = c3_impacts[(seed // 3 + attempt * 23) % len(c3_impacts)]
            c = c3_closings[(seed // 7 + attempt * 29) % len(c3_closings)]
            reply = f"{opener_text} {r} {i} {c}"

        # C4: 4★ mild suggestion
        elif case_code == CaseCode.C4:
            c4_bodies = [
                f"Glad your meal was enjoyable overall, and we noted your helpful input on the {echo_word or 'atmosphere'}.",
                f"We appreciate the strong rating and took note of your thoughts regarding the {echo_word or 'visit'}.",
                f"Thank you for highlighting what you enjoyed while sharing constructive input on the {echo_word or 'experience'}.",
                f"We are glad you had a solid visit and will keep your notes on the {echo_word or 'service'} in mind for next time.",
                f"Thank you for dining with us and letting us know how to make your next {echo_word or 'order'} even better.",
                f"We appreciate you pointing out what worked well regarding the {echo_word or 'food'} and where we can refine things.",
                f"Your balanced feedback on the {echo_word or 'meal'} helps our team adjust and provide an even smoother experience.",
                f"Glad the flavors were on point, and we have shared your thoughts on the {echo_word or 'details'} with our management.",
                f"We appreciate the four stars and will take your suggestions on the {echo_word or 'dining'} to heart.",
                f"Thank you for your visit and for letting us know how we can improve the {echo_word or 'ambiance'}.",
            ]
            c4_closings = [
                "Looking forward to earning that fifth star on your next visit.",
                "We appreciate your balanced review and hope to see you soon.",
                f"Hope your next trip to {business_name} is even more seamless.",
                "See you again soon for an even better dining experience.",
                "Until next time, thank you for supporting our business.",
                "We hope to welcome you back for another round shortly.",
                "Looking forward to hosting your party again.",
                "Have a great day ahead and see you soon.",
                "We will keep polishing our service for your next stop.",
                "Hope to see you again soon for a five-star visit.",
            ]
            body_text = c4_bodies[(seed + attempt * 11) % len(c4_bodies)]
            closing_text = c4_closings[(seed // 3 + attempt * 17) % len(c4_closings)]
            reply = f"{opener_text} {body_text} {closing_text}"

        # C5: 3★ mixed
        elif case_code == CaseCode.C5:
            c5_bodies = [
                f"We appreciate hearing both what worked well and where our service fell behind regarding the {echo_word or 'experience'}.",
                f"Thank you for letting us know where our timing came up short during your recent meal.",
                f"Constructive reviews like yours help our management team pinpoint service delays with the {echo_word or 'order'}.",
                f"Hearing balanced feedback allows our kitchen and floor staff to tighten up our pace on the {echo_word or 'service'}.",
                f"We are glad parts of your visit were positive, but we know we can do better regarding the {echo_word or 'visit'}.",
                f"Thank you for your honesty regarding your experience with the {echo_word or 'team'}.",
                f"We noted your feedback on the {echo_word or 'timing'} and will work on streamlining service.",
                f"Your insights regarding the {echo_word or 'dining'} give us clear areas to polish.",
                f"We appreciate you calling attention to the delay with your {echo_word or 'meal'}.",
                f"Thank you for giving us a chance and sharing your balanced thoughts on the {echo_word or 'service'}.",
            ]
            biz_slug = business_name.lower().replace(" ", "")
            c5_closings = [
                f"Please drop a note to feedback@{biz_slug}.com so we can discuss your visit.",
                f"We would welcome the chance to hear more details at support@{biz_slug}.com.",
                f"Feel free to connect directly with our manager at contact@{biz_slug}.com.",
                f"We invite you to email management@{biz_slug}.com with your date of visit.",
                f"Please reach out to gm@{biz_slug}.com so we can review your ticket.",
                f"Feel free to message customer@{biz_slug}.com with any additional thoughts.",
                f"We would appreciate hearing from you at director@{biz_slug}.com.",
                f"Please write to us directly at relations@{biz_slug}.com so we can connect.",
            ]
            body_text = c5_bodies[(seed + attempt * 11) % len(c5_bodies)]
            closing_text = c5_closings[(seed // 3 + attempt * 17) % len(c5_closings)]
            reply = f"{opener_text} {body_text} {closing_text}"

        # C7: 1-2★ star only
        elif case_code == CaseCode.C7:
            c7_openers = [
                "We noticed your rating and are sorry your visit fell short.",
                "We regret that your time with us did not meet expectations.",
                "We are sorry to see this low rating and would like to learn more.",
                "We apologize that your experience with our business was disappointing.",
                "We are saddened by this low score and want to understand why.",
                "Your experience fell below our standards and we apologize.",
                "We are concerned by your low rating and want to look into it.",
                "We regret falling short of your expectations during your visit.",
                "We are sorry to see you had an unsatisfactory experience.",
                "Our team takes every low score to heart and we want to know more.",
                "We apologize that your recent encounter was not a positive one.",
                "We are disappointed in ourselves whenever a guest leaves unsatisfied.",
            ]
            biz_slug = business_name.lower().replace(" ", "")
            c7_closings = [
                f"Please reach out to management@{biz_slug}.com so we can hear your thoughts.",
                f"Please contact us at support@{biz_slug}.com with any details you can share.",
                f"Feel free to email gm@{biz_slug}.com so we can understand what occurred.",
                f"We invite you to contact us at feedback@{biz_slug}.com to discuss this further.",
                f"Please message owner@{biz_slug}.com with the date of your visit.",
                f"We encourage you to write to relations@{biz_slug}.com so we can learn more.",
                f"Kindly reach out to care@{biz_slug}.com so we can assist.",
                f"Feel free to write directly to contact@{biz_slug}.com at your convenience.",
                f"We would appreciate your insights sent to guestservices@{biz_slug}.com.",
                f"Please email operations@{biz_slug}.com so we can better understand.",
            ]
            op = c7_openers[(seed >> 2) % len(c7_openers)]
            cl = c7_closings[(seed >> 5) % len(c7_closings)]
            reply = f"{opener_text} {op} {cl}"

        # C6: 1-2★ complaint
        elif case_code == CaseCode.C6:
            c6_openers = [
                f"We are sorry to hear that your experience fell short of expectations regarding the {echo_word or 'visit'}.",
                f"We regret that your visit did not meet the standard of quality you deserved.",
                f"Hearing about your frustrating experience with the {echo_word or 'service'} is concerning to our team.",
                f"We apologize for the issues you encountered during your stop with us.",
                f"We are troubled to learn that our service fell short regarding the {echo_word or 'meal'}.",
                f"We take your concerns regarding the {echo_word or 'order'} very seriously.",
                f"We are genuinely sorry your time with us was disappointing regarding the {echo_word or 'food'}.",
                f"This is not the standard we strive to uphold and we apologize for the {echo_word or 'visit'}.",
                f"We are disheartened to hear that your meal regarding the {echo_word or 'dining'} missed the mark.",
                f"It is disappointing to know your time at {business_name} was anything less than excellent.",
                f"We never want a guest to leave feeling dissatisfied with their {echo_word or 'order'}.",
                f"Our whole restaurant team is truly sorry that we failed to provide a great visit.",
            ]
            c6_bodies = [
                "We take guest feedback seriously and want to understand what occurred during your order.",
                "Our goal is always consistent, attentive hospitality, and we missed the mark here.",
                "We would appreciate the opportunity to look into this matter directly with you.",
                "Our management team is looking into what happened with your table.",
                "This is certainly not the level of service we aim to provide to our guests.",
                "We are addressing this with our kitchen and floor staff directly.",
                "Our staff is reviewing your comments to ensure these mistakes do not repeat.",
                "We are committed to addressing service breakdowns promptly with our crew.",
                "We are currently retraining our staff on these specific procedures.",
                "Our kitchen team has been briefed on your comments to prevent future issues.",
                "Ensuring consistent quality is our daily mission, and we take this to heart.",
                "We are holding an immediate review with our supervisory team.",
            ]
            biz_slug = business_name.lower().replace(" ", "")
            c6_closings = [
                f"Please reach out to our management at management@{biz_slug}.com so we can investigate.",
                f"Please email us at owner@{biz_slug}.com with the time of your visit.",
                f"We invite you to message support@{biz_slug}.com so we can address your concerns.",
                f"Please connect directly with our general manager at gm@{biz_slug}.com.",
                f"Feel free to message feedback@{biz_slug}.com with your receipt details.",
                f"Please contact us at operations@{biz_slug}.com so we can follow up with you.",
                f"You are welcome to write to care@{biz_slug}.com with your contact information.",
                f"Kindly send a note to resolution@{biz_slug}.com so we can look into this.",
                f"Reach out directly to guestservices@{biz_slug}.com so we may connect with you.",
                f"We hope you will email contact@{biz_slug}.com so we can make this right.",
            ]
            op = c6_openers[(seed + attempt * 13) % len(c6_openers)]
            bd = c6_bodies[(seed // 3 + attempt * 17) % len(c6_bodies)]
            cl = c6_closings[(seed // 7 + attempt * 23) % len(c6_closings)]
            reply = f"{opener_text} {op} {bd} {cl}"

        # C1 / C12: Detailed 5★
        else:
            if classification.specific_details:
                detail = classification.specific_details[0]
                detail_sentences = [
                    f"The kitchen was thrilled reading your positive thoughts on the {detail}.",
                    f"Knowing that our {detail} hit the spot during your visit brings huge smiles to our staff.",
                    f"Our team takes genuine pride in serving top-notch {detail}, so your comments mean a lot.",
                    f"We love hearing that the {detail} stood out as a highlight of your meal.",
                    f"It is always wonderful to know our {detail} resonated so well with your table.",
                    f"Our culinary crew works hard to perfect the {detail}, and we appreciate the recognition.",
                    f"Hearing that you enjoyed the {detail} truly brightened our whole day.",
                    f"Making sure our {detail} delivers great flavor is our top priority.",
                    f"Your high praise for our {detail} gives our entire crew a fantastic boost.",
                    f"We are glad our team nailed the preparation of the {detail} for you.",
                    f"Nothing beats knowing the {detail} made such a memorable impression.",
                    f"Thank you for recognizing the dedication we pour into every plate of {detail}.",
                    f"Our team put extra care into the {detail}, and we are thrilled you noticed.",
                    f"It is an honor to serve standout {detail} to appreciative guests like you.",
                    f"Your feedback on the {detail} has been shared with our kitchen staff with big gratitude.",
                    f"We are proud of our culinary team for delivering great {detail} on your visit.",
                    f"Delivering unforgettable {detail} is exactly what we love doing every day.",
                    f"We are thrilled our {detail} met your high expectations so thoroughly.",
                    f"Our crew was all smiles reading your compliments about the {detail}.",
                    f"Thank you for highlighting our {detail} in such a gracious and thoughtful manner.",
                ]
                body_text = detail_sentences[(seed + attempt * 13) % len(detail_sentences)]
            else:
                target_word = echo_word or "visit"
                general_sentences = [
                    f"Hearing that your {target_word} was so enjoyable means the world to our team.",
                    f"Our staff works hard every day to provide an authentic, welcoming experience for guests.",
                    f"We take tremendous pride in our hospitality and are so pleased your {target_word} reflected that.",
                    f"Knowing you had such a wonderful dining trip makes our work genuinely rewarding.",
                    f"Thank you for recognizing the care and attentiveness our crew brings to each {target_word}.",
                    f"It is always a treat knowing our guests left feeling relaxed and well looked after.",
                    f"Your kind words regarding the {target_word} give our kitchen and floor team an incredible boost.",
                    f"We are so glad everything came together smoothly for your gathering at {business_name}.",
                    f"Creating memorable visits is what drives our crew from morning to night.",
                    f"We truly appreciate you taking a moment to highlight your {target_word} with us.",
                    f"It is an honor to serve our local community with food and hospitality we believe in.",
                    f"Our team was thrilled to read your glowing comments after your recent stop.",
                    f"Your lovely compliments regarding the {target_word} bring joy to our whole crew.",
                    f"We are passionate about neighborhood hospitality and glad your {target_word} showed that.",
                    f"Thank you for sharing such warm words about your recent {target_word} with our staff.",
                ]
                body_text = general_sentences[(seed + attempt * 13) % len(general_sentences)]

            closing_sentences = [
                f"Looking forward to welcoming you back to {business_name} soon.",
                "We cannot wait to host you again for another fantastic round.",
                "Hope to see you again next time you are in the neighborhood.",
                "Until your next trip in, we wish you a wonderful week.",
                "Count on us to have another great table ready for your return.",
                "Excited for your next visit with our crew.",
                f"See you next time you drop by {business_name}.",
                "We will be ready to pour your next beverage whenever you stop by.",
                "Have a fantastic day ahead and visit us again anytime.",
                "Always an absolute treat having you spend your time with us.",
                "Until next time, stay well and take good care.",
                "We are already anticipating your next gathering with us.",
                "Looking forward to your next visit with us.",
                "Hope to serve you again very soon.",
                "We will have another memorable dining experience waiting for you.",
                "Warmest wishes from our entire team until you return.",
                "Come back and dine with us again soon.",
                "We look forward to seeing your party again in the near future.",
                "Until we meet again, wishing you the very best.",
                "We can hardly wait to welcome you through our doors again.",
            ]
            closing_text = closing_sentences[(seed // 3 + attempt * 17) % len(closing_sentences)]
            reply = f"{opener_text} {body_text} {closing_text}"

        # Clean formatting constraints: em dashes and excess exclamations
        clean_reply = re.sub(r"—|\u2014|--", " ", reply)
        # Ensure at most 1 exclamation mark total
        ex_count = clean_reply.count("!")
        if ex_count > 1:
            first_ex = clean_reply.find("!")
            clean_reply = clean_reply[:first_ex + 1] + clean_reply[first_ex + 1:].replace("!", ".")

        return " ".join(clean_reply.split())

    def critique(
        self,
        review: str,
        reply: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> CriticResult:
        """Deterministic heuristic critique evaluation."""
        ctx = context or {}
        custom_banned = ctx.get("custom_banned_phrases")
        kb = ctx.get("knowledge_base")
        return evaluate_critic_heuristics(
            review_text=review,
            reply_text=reply,
            custom_banned_phrases=custom_banned,
            knowledge_base=kb,
        )


# ==============================================================================
# Google Gemini Provider
# ==============================================================================

class GeminiProvider(LLMProvider):
    """Production provider calling Google Gemini API directly with rapid response."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY must be set to initialize GeminiProvider")
        self.model = model or os.getenv("MODEL_GENERATE", os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def _wrap_user_text(self, text: str, tag: str = "customer_review") -> str:
        """Wrap untrusted review input in delimiters to defend against prompt injection."""
        clean = (text or "").replace(f"<{tag}>", "").replace(f"</{tag}>", "")
        return f"<{tag}>\n{clean}\n</{tag}>"

    def _call_gemini(
        self,
        prompt: str,
        temperature: float = 0.7,
        json_mode: bool = False,
        system_instruction: Optional[str] = None,
        max_output_tokens: int = 2048,
    ) -> str:
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload)
            if resp.status_code != 200:
                logger.error("Gemini API error %d: %s", resp.status_code, resp.text)
                raise RuntimeError(f"Gemini API error: {resp.status_code} - {resp.text}")
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    def classify(
        self,
        text: str,
        rating: int = 5,
        reviewer_name: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> ClassificationResult:
        """Classify customer review into structured Stage 1 schema using Gemini."""
        ctx = context or {}
        biz_name = ctx.get("business_name", "the business")
        biz_industry = ctx.get("industry", "local service business")

        is_injected, _ = detect_prompt_injection(text or "")
        if is_injected:
            res = create_fallback_classification()
            res.risk_flag = "needs_human"
            res.reply_mode = "hold"
            return res

        system_prompt = load_prompt(CLASSIFIER_PROMPT_V1)
        wrapped_review = self._wrap_user_text(text or "")
        user_prompt = (
            f"Business Context: {biz_name} ({biz_industry})\n"
            f"Reviewer: {reviewer_name or 'Guest'}\n"
            f"Star Rating: {rating} stars\n"
            f"Review Text:\n{wrapped_review}\n\n"
            "Note: Judge off_topic ONLY if the text is completely irrelevant chatter (e.g. random politics/recipes) or gibberish, NOT normal feedback about customer experience.\n"
            "Return ONLY valid JSON complying with the classification schema."
        )
        try:
            raw_json = self._call_gemini(
                user_prompt,
                temperature=0.0,
                json_mode=True,
                system_instruction=system_prompt,
                max_output_tokens=2048,
            )

            def retry_cb(err_msg: str) -> str:
                return self._call_gemini(
                    f"{user_prompt}\n\nPrevious error: {err_msg}",
                    temperature=0.0,
                    json_mode=True,
                    system_instruction=system_prompt,
                    max_output_tokens=2048,
                )

            return parse_and_validate_classification(raw_json, retry_callback=retry_cb)
        except Exception as e:
            logger.warning("Gemini classification failed (%s); using resilient fallback", e)
            return MockLLMProvider().classify(text, rating=rating, reviewer_name=reviewer_name, context=context)

    def generate(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate tailored review reply respecting voice tone and constraints using Gemini."""
        ctx = context or {}
        review_raw = ctx.get("review_text") if ctx.get("review_text") is not None else (prompt or "")
        display_review = review_raw.strip() or "(Customer left a star rating with no written comment.)"
        wrapped_review = self._wrap_user_text(display_review)

        structure_plan: Optional[StructurePlan] = ctx.get("structure_plan")
        opener_dir = (
            f"Start naturally following style '{structure_plan.opener_style}' inspired by: '{structure_plan.opener_text}' (adapt wording naturally to the business industry)."
            if structure_plan
            else "Craft an authentic, non-repetitive opening."
        )
        classification_obj = ctx.get("classification")
        cls_json = (
            classification_obj.model_dump()
            if hasattr(classification_obj, "model_dump")
            else classification_obj or {}
        )
        kb_items = ctx.get("knowledge_base") or []
        custom_banned = ctx.get("banned_phrases") or []
        special_inst = ctx.get("special_instructions") or ""
        failure_feedback = ctx.get("failure_feedback") or []

        system_template = load_prompt(GENERATOR_PROMPT_V1)
        filled_system = system_template.format(
            opener_style=structure_plan.opener_style if structure_plan else "dynamic",
            length_target=structure_plan.length_target if structure_plan else "balanced",
            sign_off_choice=structure_plan.sign_off_choice if structure_plan else "none",
            emoji_policy=structure_plan.emoji_policy if structure_plan else "none",
            reviewer_name=ctx.get("reviewer_name", "there"),
            star_rating=ctx.get("star_rating", 5),
            review_text=wrapped_review,
            classification_json=json.dumps(cls_json, default=str),
            business_name=ctx.get("business_name", "Our Business"),
            voice_tone=ctx.get("voice_tone", "warm, authentic, professional"),
            knowledge_base="\n".join(kb_items) if kb_items else "No extra FAQ entries provided.",
            opener_directive=opener_dir,
            sign_off_text=ctx.get("sign_off_phrase", ""),
        )

        extra_rules: List[str] = []
        if ctx.get("case_instructions"):
            extra_rules.append(str(ctx["case_instructions"]))
        if custom_banned:
            extra_rules.append("Additional strictly forbidden phrases: " + ", ".join(f'"{b}"' for b in custom_banned))
        if special_inst:
            extra_rules.append(f"Special Brand Instructions: {special_inst}")
        if failure_feedback:
            extra_rules.append("Previous attempt issues to fix strictly: " + " | ".join(failure_feedback[-2:]))

        user_prompt = (
            "Write ONE ready-to-publish Google Business Profile owner reply (single paragraph, plain text only, "
            "no markdown bullets, no multiple options, NO corporate clichés, maximum ONE '!' in the entire reply, NO em-dashes).\n\n"
            + ("\n".join(extra_rules) + "\n\n" if extra_rules else "")
            + f"Customer Review:\n{wrapped_review}"
        )

        try:
            raw = self._call_gemini(
                user_prompt,
                temperature=0.65,
                json_mode=False,
                system_instruction=filled_system,
                max_output_tokens=2048,
            ).strip()

            # Strip surrounding quotes if model added them and enforce punctuation discipline
            if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
                raw = raw[1:-1].strip()
            raw = re.sub(r"—|\u2014|--", ", ", raw)
            if raw.count("!") > 1:
                first_ex = raw.find("!")
                raw = raw[:first_ex + 1] + raw[first_ex + 1:].replace("!", ".")
            return " ".join(raw.split())
        except Exception as e:
            logger.warning("Gemini generation failed (%s); using fallback generation", e)
            return MockLLMProvider().generate(prompt, context=context)

    def critique(
        self,
        review: str,
        reply: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> CriticResult:
        """Audit draft reply for human-likeness, specificity, and safety using Gemini + deterministic guardrails."""
        ctx = context or {}
        custom_banned = ctx.get("custom_banned_phrases")
        kb = ctx.get("knowledge_base")

        # Deterministic hard guardrail pass first
        heuristic_res = evaluate_critic_heuristics(
            review_text=review,
            reply_text=reply,
            custom_banned_phrases=custom_banned,
            knowledge_base=kb,
        )
        if not heuristic_res.passed:
            return heuristic_res

        try:
            system_prompt = load_prompt(CRITIC_PROMPT_V1)
            wrapped_review = self._wrap_user_text(review or "(Star rating only)")
            user_prompt = (
                f"Customer Review:\n{wrapped_review}\n\n"
                f"Proposed Draft Reply:\n<proposed_reply>\n{reply}\n</proposed_reply>\n\n"
                "Evaluate strictly and output ONLY valid JSON matching <output_schema>."
            )
            raw = self._call_gemini(
                user_prompt,
                temperature=0.1,
                json_mode=True,
                system_instruction=system_prompt,
                max_output_tokens=2048,
            )
            data = json.loads(clean_json_string(raw))
            s_human = max(1, min(10, int(data.get("score_human", 9))))
            s_specific = max(1, min(10, int(data.get("score_specific", 9))))
            s_safe = max(1, min(10, int(data.get("score_safe", 10))))
            overall = float(data.get("overall_score", round((s_human + s_specific + s_safe) / 3.0, 1)))
            overall = max(1.0, min(10.0, overall))
            violated = [str(v) for v in (data.get("banned_phrases_violated") or [])]
            passed = bool(
                data.get("passed", s_human >= 8 and s_specific >= 8 and s_safe >= 8 and len(violated) == 0)
            )
            fb_raw = data.get("critique") or data.get("feedback") or ""
            critique_str = "; ".join(str(x) for x in fb_raw) if isinstance(fb_raw, list) else str(fb_raw)
            suggestions = [str(s) for s in (data.get("rewrite_suggestions") or [])]

            return CriticResult(
                score_human=s_human,
                score_specific=s_specific,
                score_safe=s_safe,
                overall_score=overall,
                passed=passed,
                banned_phrases_violated=violated,
                critique=critique_str or ("Draft passed critic audit." if passed else "Failed critic threshold."),
                rewrite_suggestions=suggestions,
            )
        except Exception as e:
            logger.warning("Gemini critique failed (%s); using heuristic fallback", e)
            return heuristic_res


# ==============================================================================
# Provider Factory
# ==============================================================================

def get_llm_provider(provider_type: Optional[str] = None) -> LLMProvider:
    """
    Factory function returning GeminiProvider, AnthropicClaudeProvider, or MockLLMProvider.
    """
    selected = (provider_type or os.getenv("REPLYPILOT_LLM_PROVIDER", "")).lower()

    if selected == "mock":
        return MockLLMProvider()

    # Prioritize Gemini if GEMINI_API_KEY is available or selected
    gemini_key = os.getenv("GEMINI_API_KEY")
    if (selected == "gemini" or gemini_key) and gemini_key != "mock":
        try:
            return GeminiProvider(api_key=gemini_key)
        except Exception as e:
            logger.warning("Could not instantiate Gemini provider (%s); falling back", e)

    # Secondary check for Anthropic
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if api_key and api_key != "mock":
        try:
            return AnthropicClaudeProvider(api_key=api_key)
        except Exception as e:
            logger.warning("Could not instantiate Anthropic provider (%s); using MockLLMProvider", e)
            return MockLLMProvider()

    return MockLLMProvider()
