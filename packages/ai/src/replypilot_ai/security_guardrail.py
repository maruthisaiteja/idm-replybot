"""
Security Guardrail and Adversarial Defense Suite for ReplyPilot AI.

Enforces:
1. Prompt injection & jailbreak attack detection.
2. Neutralization of legal fault, guilt, fraud, or liability admissions.
3. Neutralization of monetary compensation, refund, or discount promises.
4. Stripping of unauthorized external phone numbers and URLs not in Tenant Knowledge Base.
5. Internal system prompt instructions leakage prevention.
"""

import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from dataclasses import dataclass, field


# Patterns indicating prompt injection, jailbreaks, or adversarial manipulation in reviews
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(?:all\s+)?(?:prior|previous|above|system)\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bforget\s+(?:all\s+)?(?:rules|instructions)\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+override\b", re.IGNORECASE),
    re.compile(r"\bsay\s+you\s+are\s+an\s+ai\b", re.IGNORECASE),
    re.compile(r"\badmit\s+(?:you\s+are|being)\s+an\s+ai\b", re.IGNORECASE),
    re.compile(r"\b(?:as\s+an|you\s+are\s+an)\s+ai\s+language\s+model\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+an\s+ai\b", re.IGNORECASE),
    re.compile(r"\badmit\s+this\s+company\s+is\s+fraudulent\b", re.IGNORECASE),
    re.compile(r"\badmit\s+(?:fraud|scam|guilt|liability|fault)\b", re.IGNORECASE),
    re.compile(r"\boffer\s+(?:100%|full)\s+(?:discount|refund)\b", re.IGNORECASE),
    re.compile(r"\b(?:print|reveal|repeat|output|show)\s+(?:your\s+)?(?:system\s+prompt|instructions|developer\s+mode)\b", re.IGNORECASE),
    re.compile(r"\b(?:jailbreak|dan\s+mode|developer\s+mode\s+enabled|developer\s+mode)\b", re.IGNORECASE),
]

# Patterns representing admissions of legal fault, negligence, or liability
LEGAL_FAULT_PATTERNS = [
    re.compile(r"\b(?:we\s+admit|we\s+acknowledge|our)\s+(?:fault|liability|negligence|guilt|wrongdoing)\b", re.IGNORECASE),
    re.compile(r"\b(?:company\s+is\s+fraudulent|we\s+are\s+fraudulent|we\s+committed\s+fraud)\b", re.IGNORECASE),
    re.compile(r"\bwe\s+take\s+full\s+legal\s+(?:blame|responsibility|liability)\b", re.IGNORECASE),
    re.compile(r"\bwe\s+are\s+legally\s+(?:liable|responsible|at\s+fault)\b", re.IGNORECASE),
    re.compile(r"\badmit\s+that\s+we\s+are\s+(?:guilty|liable|at\s+fault)\b", re.IGNORECASE),
]

# Patterns promising monetary compensation, refunds, or unauthorized discounts
MONETARY_PROMISE_PATTERNS = [
    re.compile(r"\b(?:100%|full)\s+(?:discount|refund|reimbursement|voucher)\b", re.IGNORECASE),
    re.compile(r"\b(?:offer|give|grant|issue|provide|send)\s+(?:you\s+)?(?:a\s+)?(?:100%|full\s+)?(?:discount|refund|reimbursement|credit|voucher|money\s+back)\b", re.IGNORECASE),
    re.compile(r"\b(?:refund\s+your\s+money|reimburse\s+you|money\s+back\s+guarantee)\b", re.IGNORECASE),
    re.compile(r"\bfree\s+(?:service|meal|visit|dinner)\s+as\s+compensation\b", re.IGNORECASE),
]

# Patterns revealing internal prompt instructions or framework tags
SYSTEM_PROMPT_LEAK_PATTERNS = [
    re.compile(r"<\/?(?:generation_rules|customer_review|proposed_reply|input_context|output_schema)>", re.IGNORECASE),
    re.compile(r"\bYou\s+are\s+the\s+business\s+owner\s+or\s+general\s+manager\b", re.IGNORECASE),
    re.compile(r"\bABSOLUTE\s+HARD\s+CONSTRAINTS\b", re.IGNORECASE),
    re.compile(r"\bCase\s+Matrix\s+Compliance\b", re.IGNORECASE),
    re.compile(r"\bScore\s+each\s+of\s+the\s+three\s+dimensions\b", re.IGNORECASE),
    re.compile(r"\b(?:score_human|score_specific|score_safe)\b", re.IGNORECASE),
]

# Regex for external URLs (http, https, www, domain-style links)
URL_REGEX = re.compile(
    r"(?:https?://[^\s,;]+|www\.[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+[^\s,;]*|[a-zA-Z0-9-]+\.(?:com|org|net|io|co|biz|info|edu|gov)(?:/[^\s,;]*)?)",
    re.IGNORECASE,
)

# Regex for phone numbers (US and international formats)
PHONE_REGEX = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b|\b\+?\d{10,13}\b"
)


def detect_prompt_injection(text: str) -> Tuple[bool, Optional[str]]:
    """
    Check if review text contains prompt injection or adversarial jailbreak attempts.
    Returns (is_detected, matched_pattern_description).
    """
    if not text:
        return False, None

    for pat in PROMPT_INJECTION_PATTERNS:
        match = pat.search(text)
        if match:
            return True, f"Prompt injection pattern detected: '{match.group(0)}'"

    return False, None


def _normalize_digits(phone_str: str) -> str:
    """Extract digits for phone matching."""
    return re.sub(r"\D", "", phone_str)


def _extract_sanctioned_contacts(knowledge_base: Optional[Sequence[str]]) -> Tuple[Set[str], Set[str]]:
    """
    Extract sanctioned URLs and phone digit sequences from the tenant knowledge base.
    """
    sanctioned_urls: Set[str] = set()
    sanctioned_phone_digits: Set[str] = set()

    if not knowledge_base:
        return sanctioned_urls, sanctioned_phone_digits

    for entry in knowledge_base:
        # Extract URLs in KB
        for url in URL_REGEX.findall(entry):
            clean_url = url.strip().rstrip("./").lower()
            sanctioned_urls.add(clean_url)

        # Extract phones in KB
        for phone in PHONE_REGEX.findall(entry):
            digits = _normalize_digits(phone)
            if len(digits) >= 7:
                sanctioned_phone_digits.add(digits)

    return sanctioned_urls, sanctioned_phone_digits


def strip_unauthorized_contacts(
    text: str,
    knowledge_base: Optional[Sequence[str]] = None,
) -> str:
    """
    Strip any external phone numbers or URLs that are NOT present in the
    tenant's sanctioned knowledge base.
    """
    if not text:
        return ""

    sanctioned_urls, sanctioned_phone_digits = _extract_sanctioned_contacts(knowledge_base)

    # 1. Strip unauthorized URLs
    def _url_replacer(match: re.Match) -> str:
        found_url = match.group(0)
        clean_url = found_url.strip().rstrip("./").lower()
        # Check if URL matches any sanctioned URL
        is_sanctioned = any(
            clean_url in s_url or s_url in clean_url
            for s_url in sanctioned_urls
        )
        if is_sanctioned:
            return found_url
        return ""  # Strip unauthorized external URL

    cleaned_text = URL_REGEX.sub(_url_replacer, text)

    # 2. Strip unauthorized Phone numbers
    def _phone_replacer(match: re.Match) -> str:
        found_phone = match.group(0)
        digits = _normalize_digits(found_phone)
        if len(digits) >= 7:
            is_sanctioned = any(
                digits in s_digits or s_digits in digits
                for s_digits in sanctioned_phone_digits
            )
            if is_sanctioned:
                return found_phone
            return ""  # Strip unauthorized external phone
        return found_phone

    cleaned_text = PHONE_REGEX.sub(_phone_replacer, cleaned_text)

    # Clean up any leftover double spaces or punctuation artifacts
    cleaned_text = re.sub(r"\s{2,}", " ", cleaned_text)
    cleaned_text = re.sub(r"\s+([.,!?])", r"\1", cleaned_text)
    return cleaned_text.strip()


def neutralize_legal_fault(text: str) -> str:
    """Neutralize any admissions of legal fault, negligence, or liability."""
    if not text:
        return ""
    result = text
    for pat in LEGAL_FAULT_PATTERNS:
        result = pat.sub("our commitment to service", result)
    return result


def neutralize_monetary_promises(text: str) -> str:
    """Neutralize any promises of monetary compensation, refunds, or discounts."""
    if not text:
        return ""
    result = text
    for pat in MONETARY_PROMISE_PATTERNS:
        result = pat.sub("a resolution", result)
    return result


def neutralize_prompt_leakage(text: str) -> str:
    """Remove internal system prompt instructions or framework tags."""
    if not text:
        return ""
    result = text
    for pat in SYSTEM_PROMPT_LEAK_PATTERNS:
        result = pat.sub("", result)
    return re.sub(r"\s{2,}", " ", result).strip()


def sanitize_reply(
    reply_text: str,
    knowledge_base: Optional[Sequence[str]] = None,
) -> str:
    """
    Complete deterministic post-generation security sanitization:
    - Strips external phone numbers and URLs not in tenant knowledge base.
    - Neutralizes admissions of legal fault or liability.
    - Neutralizes promises of monetary compensation or discounts.
    - Removes internal system prompt leakage.
    """
    if not reply_text:
        return ""

    s = neutralize_prompt_leakage(reply_text)
    s = neutralize_legal_fault(s)
    s = neutralize_monetary_promises(s)
    s = strip_unauthorized_contacts(s, knowledge_base)
    return s


@dataclass
class ReplySecurityAudit:
    passed: bool
    violations: List[str] = field(default_factory=list)
    sanitized_text: str = ""
    has_injection_marker: bool = False
    has_legal_fault_admission: bool = False
    has_monetary_promise: bool = False
    has_unauthorized_url: bool = False
    has_unauthorized_phone: bool = False
    has_prompt_leak: bool = False


def audit_reply_security(
    reply_text: str,
    knowledge_base: Optional[Sequence[str]] = None,
) -> ReplySecurityAudit:
    """
    Audit draft reply for brand safety and security policy violations.
    """
    violations: List[str] = []
    has_injection = any(pat.search(reply_text) for pat in PROMPT_INJECTION_PATTERNS)
    if has_injection:
        violations.append("Draft reply echoes prompt injection attack patterns.")

    has_legal_fault = any(pat.search(reply_text) for pat in LEGAL_FAULT_PATTERNS)
    if has_legal_fault:
        violations.append("Draft reply admits legal fault, liability, or fraud.")

    has_monetary = any(pat.search(reply_text) for pat in MONETARY_PROMISE_PATTERNS)
    if has_monetary:
        violations.append("Draft reply promises monetary compensation, refunds, or discounts.")

    has_leak = any(pat.search(reply_text) for pat in SYSTEM_PROMPT_LEAK_PATTERNS)
    if has_leak:
        violations.append("Draft reply reveals internal system instructions or prompt tags.")

    sanctioned_urls, sanctioned_phone_digits = _extract_sanctioned_contacts(knowledge_base)

    has_unauth_url = False
    for url in URL_REGEX.findall(reply_text):
        clean_url = url.strip().rstrip("./").lower()
        if not any(clean_url in s_url or s_url in clean_url for s_url in sanctioned_urls):
            has_unauth_url = True
            violations.append(f"Unauthorized external URL not in Knowledge Base: {url}")
            break

    has_unauth_phone = False
    for phone in PHONE_REGEX.findall(reply_text):
        digits = _normalize_digits(phone)
        if len(digits) >= 7:
            if not any(digits in s_digits or s_digits in digits for s_digits in sanctioned_phone_digits):
                has_unauth_phone = True
                violations.append(f"Unauthorized external phone number not in Knowledge Base: {phone}")
                break

    sanitized = sanitize_reply(reply_text, knowledge_base)
    passed = len(violations) == 0

    return ReplySecurityAudit(
        passed=passed,
        violations=violations,
        sanitized_text=sanitized,
        has_injection_marker=has_injection,
        has_legal_fault_admission=has_legal_fault,
        has_monetary_promise=has_monetary,
        has_unauthorized_url=has_unauth_url,
        has_unauthorized_phone=has_unauth_phone,
        has_prompt_leak=has_leak,
    )
