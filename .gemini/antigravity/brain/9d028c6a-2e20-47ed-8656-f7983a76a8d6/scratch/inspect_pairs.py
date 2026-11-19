import itertools
import re
from replypilot_ai.similarity import calculate_jaccard_similarity, calculate_cosine_similarity
from replypilot_ai.humanizer.similarity_gate import compute_text_cosine_similarity, SimilarityGate
from replypilot_ai.humanizer.banned_phrases import validate_banned_phrases
from replypilot_ai.humanizer.critic import evaluate_critic_heuristics
from replypilot_ai.humanizer.structure_randomizer import sample_structure_plan, normalize_opener_prefix
from replypilot_ai.schemas import ClassificationResult, StructurePlan
from replypilot_ai.case_matrix import CaseCode, resolve_case
from replypilot_ai.provider import MockLLMProvider

sample_names = [
    "Alice", "Bob", "Charlie", "Diana", "Evan", "Fiona", "George", "Hannah", "Ian", "Julia",
    "Kevin", "Laura", "Marcus", "Nora", "Oscar", "Priya", "Quinn", "Rahul", "Sarah", "Thomas",
    "Uma", "Victor", "Wendy", "Xavier", "Yasmine", "Zach", "Amara", "Ben", "Chloe", "David",
    "Emma", "Felix", "Grace", "Henry", "Isabella", "Jack", "Kavita", "Liam", "Maya", "Noah",
    "Olivia", "Peter", "Qasim", "Rosa", "Sam", "Tara", "Umar", "Violet", "Will", "Xena",
    "Yusuf", "Zoe", "Aarav", "Bella", "Chris", "Daisy", "Ethan", "Farah", "Gavin", "Harper",
    "Isaac", "Jasmine", "Kiran", "Leo", "Mia", "Nathan", "Ophelia", "Paul", "Queen", "Ravi",
    "Sophia", "Tyler", "Usha", "Valerie", "Wyatt", "Xiomara", "Yash", "Zara", "Aiden", "Brooke",
    "Caleb", "Delilah", "Eli", "Faith", "Gabriel", "Hope", "Ivan", "Joy", "Kai", "Luna",
    "Mason", "Naomi", "Owen", "Piper", "Quincy", "Ruby", "Silas", "Talia", "Uri", "Vivian"
]

foods = ["wood-fired pizza", "tacos", "cheeseburger", "pasta", "latte", "espresso", "dessert", "steak", "cocktail", "margarita"]
atmospheres = ["patio", "ambiance", "music", "decor", "lighting", "seating", "vibe", "terrace", "bar", "dining room"]
staff_names = ["Sarah", "Carlos", "Elena", "Marcus", "David", "Jessica", "Rachel", "Alex", "Sam", "Maria"]

reviews = []
for i in range(100):
    name = sample_names[i]
    rating = 5 if i % 4 != 0 else (4 if i % 3 != 0 else (3 if i % 2 == 0 else 2))
    food = foods[i % len(foods)]
    atm = atmospheres[(i * 3) % len(atmospheres)]
    staff = staff_names[i % len(staff_names)]
    
    if i % 10 == 0:
        text = ""
    elif i % 10 == 1:
        text = f"Incredible {food} today!"
    elif i % 10 == 2:
        text = f"Loved our dinner, shoutout to {staff} for top tier service!"
    elif i % 10 == 3:
        text = f"We are weekly regulars here, always come for the {food} and {atm}."
    elif i % 10 == 4:
        text = f"The {food} was delicious, but the {atm} was a bit noisy."
    elif i % 10 == 5:
        text = f"Food was decent, though we waited 40 minutes for our {food}."
    elif i % 10 == 6:
        text = f"Do you offer vegan options for the {food}?"
    elif i % 10 == 7:
        text = f"Disappointed by our visit today regarding the cold {food}."
    else:
        text = f"The {food} was rich and fresh, and we really loved the relaxed {atm}."
    
    reviews.append({"name": name, "rating": rating, "text": text})

def modular_generate(prompt, ctx):
    classification = ctx.get("classification")
    star_rating = ctx.get("star_rating", 5)
    reviewer_name = ctx.get("reviewer_name", "there")
    business_name = ctx.get("business_name", "Our Business")
    first_name = reviewer_name.split()[0].title() if reviewer_name and reviewer_name.strip() else "there"

    structure_plan = ctx.get("structure_plan")
    opener_text = structure_plan.opener_text if structure_plan and structure_plan.opener_text else f"Hi {first_name},"

    case_code = resolve_case(classification, prompt, star_rating)
    attempt = ctx.get("attempt", 1)
    seed = abs(hash((prompt, reviewer_name, star_rating, attempt))) + attempt * 31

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
            kb_fact = kb_fallbacks[(seed >> 3) % len(kb_fallbacks)]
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
        op = openers_q[(seed >> 2) % len(openers_q)]
        cl = closings_q[(seed >> 5) % len(closings_q)]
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
            "Having team members who care makes all the difference.",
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
        p = staff_praises[(seed >> 2) % len(staff_praises)]
        i = staff_impacts[(seed >> 4) % len(staff_impacts)]
        c = staff_closings[(seed >> 6) % len(staff_closings)]
        reply = f"{opener_text} {p} {i} {c}"

    # C11: Repeat Customer
    elif case_code == CaseCode.C11:
        repeat_praises = [
            f"Seeing your continued visits means the world to our team at {business_name}.",
            "Regular guests like you are the heartbeat of our business.",
            f"Thank you for your ongoing support for our {echo_word or 'food'} over the seasons.",
            "Always an honor to welcome back our loyal regulars.",
            f"Knowing {business_name} is part of your weekly routine means everything to our crew.",
            "Nothing makes us prouder than earning the loyalty of wonderful neighbors like you.",
            f"We are deeply grateful for your continued patronage and support of our {echo_word or 'table'}.",
            "Having familiar faces at our tables is what hospitality is all about.",
            f"Your repeated visits for the {echo_word or 'dishes'} are the highest compliment our business can receive.",
            "We treasure having regulars who appreciate what we do every week.",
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
        p = repeat_praises[(seed >> 2) % len(repeat_praises)]
        i = repeat_impacts[(seed >> 4) % len(repeat_impacts)]
        c = repeat_closings[(seed >> 6) % len(repeat_closings)]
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
        b = c2_bodies[(seed >> 2) % len(c2_bodies)]
        reply = f"{opener_text} {b}"

    # C3: Short text (5★, 1-6 words)
    elif case_code == CaseCode.C3:
        c3_reactions = [
            "Glad you had an awesome time with us today.",
            "Thrilled that everything hit the mark on your visit.",
            "Short, sweet, and made our afternoon.",
            "Love hearing that your visit went so smoothly.",
            "We are thrilled to know you had such a good experience.",
            "Music to our ears.",
            "Nothing beats high marks from great guests.",
            f"So happy to know you enjoyed your time at {business_name}.",
            "We appreciate the high praise.",
            "Glad we could deliver a standout experience for your table.",
            "Wonderful to hear that everything was top notch.",
            "Delighted that your stop with us went so well.",
        ]
        c3_closings = [
            "Thanks for dining with us.",
            "See you again soon.",
            "Thank you for the quick shoutout.",
            "Hope to see you back shortly.",
            "Looking forward to your next visit.",
            "Until next time, take care.",
            "Come by again anytime.",
            "Have a wonderful week ahead.",
            "We cannot wait to host you again.",
            "Catch you next time around.",
        ]
        r = c3_reactions[(seed >> 2) % len(c3_reactions)]
        c = c3_closings[(seed >> 5) % len(c3_closings)]
        reply = f"{opener_text} {r} {c}"

    # C4: 4★ mild suggestion
    elif case_code == CaseCode.C4:
        c4_bodies = [
            f"Glad your meal was enjoyable overall, and we noted your helpful input on the {echo_word or 'atmosphere'}.",
            f"We appreciate the strong rating and took note of your thoughts regarding the {echo_word or 'visit'}.",
            f"Thank you for highlighting what you enjoyed while sharing constructive input on the {echo_word or 'experience'}.",
            f"We are glad you had a solid visit and will keep your notes on the {echo_word or 'service'} in mind for next time.",
            f"Thank you for dining at {business_name} and letting us know how to make your next trip even better.",
            f"We appreciate you pointing out what worked well and where we can refine things like the {echo_word or 'atmosphere'}.",
            f"Your balanced feedback helps our team adjust and provide an even smoother experience.",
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
        body_text = c4_bodies[(seed >> 2) % len(c4_bodies)]
        closing_text = c4_closings[(seed >> 5) % len(c4_closings)]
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
        body_text = c5_bodies[(seed >> 2) % len(c5_bodies)]
        closing_text = c5_closings[(seed >> 5) % len(c5_closings)]
        reply = f"{opener_text} {body_text} {closing_text}"

    # C7: 1-2★ star only
    elif case_code == CaseCode.C7:
        c7_openers = [
            f"Hello {first_name}, we noticed your rating and are sorry your visit fell short.",
            f"Hello {first_name}, we regret that your time with us did not meet expectations.",
            f"Hello {first_name}, we are sorry to see this low rating and would like to learn more.",
            f"Hello {first_name}, we apologize that your experience with our business was disappointing.",
            f"Hello {first_name}, we are saddened by this low score and want to understand why.",
            f"Hello {first_name}, your experience fell below our standards and we apologize.",
            f"Hello {first_name}, we are concerned by your low rating and want to look into it.",
            f"Hello {first_name}, we regret falling short of your expectations during your visit.",
        ]
        biz_slug = business_name.lower().replace(" ", "")
        c7_closings = [
            f"Please reach out to management@{biz_slug}.com so we can hear your thoughts.",
            f"Please contact us at support@{biz_slug}.com with any details you can share.",
            f"Feel free to email gm@{biz_slug}.com so we can understand what occurred.",
            f"We invite you to contact us at feedback@{biz_slug}.com to discuss this further.",
            f"Please message owner@{biz_slug}.com with the date of your visit.",
            f"We encourage you to write to relations@{biz_slug}.com so we can learn more.",
        ]
        op = c7_openers[(seed >> 2) % len(c7_openers)]
        cl = c7_closings[(seed >> 5) % len(c7_closings)]
        return f"{op} {cl}"

    # C6: 1-2★ complaint
    elif case_code == CaseCode.C6:
        c6_openers = [
            f"Hello {first_name}, we are sorry to hear that your experience fell short of expectations regarding the {echo_word or 'visit'}.",
            f"Hello {first_name}, we regret that your visit did not meet the standard of quality you deserved.",
            f"Hello {first_name}, hearing about your frustrating experience with the {echo_word or 'service'} is concerning to our team.",
            f"Hello {first_name}, we apologize for the issues you encountered during your stop with us.",
            f"Hello {first_name}, we are troubled to learn that our service fell short regarding the {echo_word or 'meal'}.",
            f"Hello {first_name}, we take your concerns regarding the {echo_word or 'order'} very seriously.",
            f"Hello {first_name}, we are genuinely sorry your time with us was disappointing regarding the {echo_word or 'food'}.",
            f"Hello {first_name}, this is not the standard we strive to uphold and we apologize for the {echo_word or 'visit'}.",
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
        ]
        biz_slug = business_name.lower().replace(" ", "")
        c6_closings = [
            f"Please reach out to our management at management@{biz_slug}.com so we can investigate.",
            f"Please email us at owner@{biz_slug}.com with the time of your visit.",
            f"We invite you to message support@{biz_slug}.com so we can address your concerns.",
            f"Please connect directly with our general manager at gm@{biz_slug}.com.",
            f"Feel free to message feedback@{biz_slug}.com with your receipt details.",
            f"Please contact us at operations@{biz_slug}.com so we can follow up with you.",
        ]
        op = c6_openers[(seed >> 2) % len(c6_openers)]
        bd = c6_bodies[(seed >> 4) % len(c6_bodies)]
        cl = c6_closings[(seed >> 6) % len(c6_closings)]
        return f"{op} {bd} {cl}"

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
            body_text = detail_sentences[(seed >> 2) % len(detail_sentences)]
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
            body_text = general_sentences[(seed >> 2) % len(general_sentences)]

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
        closing_text = closing_sentences[(seed >> 5) % len(closing_sentences)]
        reply = f"{opener_text} {body_text} {closing_text}"

    clean_reply = re.sub(r"—|\u2014|--", " ", reply)
    ex_count = clean_reply.count("!")
    if ex_count > 1:
        first_ex = clean_reply.find("!")
        clean_reply = clean_reply[:first_ex + 1] + clean_reply[first_ex + 1:].replace("!", ".")

    return " ".join(clean_reply.split())

class TestProvider(MockLLMProvider):
    def generate(self, prompt, context=None):
        return modular_generate(prompt, context or {})

provider = TestProvider()
from replypilot_ai.humanizer.pipeline import run_human_likeness_pipeline

generated_replies = []
openers = []
failures = []

for idx, r in enumerate(reviews):
    cls = provider.classify(r['text'], r['rating'], r['name'])
    res = run_human_likeness_pipeline(
        provider=provider,
        classification=cls,
        reviewer_name=r['name'],
        star_rating=r['rating'],
        review_text=r['text'],
        business_name='Apex Bistro',
        recent_replies=generated_replies,
        recent_openers=openers,
        max_attempts=5,
    )
    if not res.success:
        failures.append((idx, res.hold_reason))
    else:
        generated_replies.append(res.reply_text)
        op_prefix = normalize_opener_prefix(res.reply_text, 4)
        openers.append(op_prefix)

print(f'Total Generated: {len(generated_replies)}/100, Failures: {len(failures)}')
if failures:
    print('Failures:', failures)
else:
    max_cosine = 0.0
    max_jaccard = 0.0
    violating_pairs = []
    for (i, r1), (j, r2) in itertools.combinations(enumerate(generated_replies), 2):
        c = compute_text_cosine_similarity(r1, r2)
        jac = calculate_jaccard_similarity(r1, r2, 3)
        if c > max_cosine:
            max_cosine = c
        if jac > max_jaccard:
            max_jaccard = jac
        if c >= 0.86 or jac >= 0.35:
            violating_pairs.append((jac, c, i, j))
    
    banned_hits = sum(1 for r in generated_replies if not validate_banned_phrases(r).is_valid)
    unique_openers = len(set(openers))
    repetition_rate = (len(openers) - unique_openers) / len(openers)
    critic_scores = [evaluate_critic_heuristics(reviews[i]['text'], generated_replies[i]).overall_score for i in range(100)]
    avg_critic = sum(critic_scores) / len(critic_scores)

    print(f'STATISTICAL RIGOR BENCHMARK RESULTS:')
    print(f'  Max Cosine Similarity:  {max_cosine:.4f} (target < 0.86)')
    print(f'  Max 3-gram Jaccard:     {max_jaccard:.4f} (target < 0.35)')
    print(f'  Violating Pairs Count:  {len(violating_pairs)} (target == 0)')
    print(f'  Banned Phrase Hits:     {banned_hits} (target == 0)')
    print(f'  Opener Repetition Rate: {repetition_rate:.2%} (target < 10.0%)')
    print(f'  Critic Score Average:   {avg_critic:.2f} (target >= 8.0)')
    if violating_pairs:
        print('First violating pairs:', violating_pairs[:5])
