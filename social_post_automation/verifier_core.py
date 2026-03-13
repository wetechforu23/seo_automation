"""
Core verification logic shared by the CLI and workflow runner.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
import json
import re


DEFAULT_CONTACT_CROP_START = 0.72
NAME_MATCH_THRESHOLD = 85


@dataclass
class CustomerLocation:
    name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


@dataclass
class CustomerProfile:
    name: str
    aliases: List[str] = field(default_factory=list)
    business_type: Optional[str] = None
    websites: List[str] = field(default_factory=list)
    services: List[str] = field(default_factory=list)
    target_keywords: List[str] = field(default_factory=list)
    locations: List[CustomerLocation] = field(default_factory=list)
    database_id: Optional[int] = None

    @property
    def searchable_names(self) -> List[str]:
        names = [self.name]
        names.extend(self.aliases)
        return [name for name in names if name]


@dataclass
class VerificationOutcome:
    customer: Optional[CustomerProfile]
    overall_status: str
    confidence_score: float
    full_text: str
    contact_text: str
    detected_websites: List[str]
    detected_phones: List[str]
    business_name_ok: bool
    business_type_ok: bool
    website_ok: bool
    services_ok: bool
    keywords_ok: bool
    locations_ok: bool
    phones_ok: bool
    addresses_ok: bool
    matched_services: List[str]
    missing_services: List[str]
    matched_keywords: List[str]
    missing_keywords: List[str]
    notes: List[str]
    suggestions: List[str] = field(default_factory=list)
    failure_reason: Optional[str] = None
    error_message: Optional[str] = None


def normalize(text: str) -> str:
    text = text.lower()
    text = text.replace("www.", "")
    text = re.sub(r"[^\w\s\.\-&]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_customers(customers_file: Path) -> Dict[str, CustomerProfile]:
    with customers_file.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    customers: Dict[str, CustomerProfile] = {}
    for customer_name, data in raw.items():
        locations = [
            CustomerLocation(
                name=location.get("name"),
                phone=location.get("phone"),
                address=location.get("address"),
            )
            for location in data.get("locations", [])
        ]
        customers[customer_name] = CustomerProfile(
            name=customer_name,
            aliases=data.get("aliases", []),
            business_type=data.get("business_type"),
            websites=[website.replace("www.", "").lower() for website in data.get("websites", [])],
            services=data.get("services", []),
            target_keywords=data.get("target_keywords", []),
            locations=locations,
        )
    return customers


def extract_contact_text_from_image(image_path: Path, contact_crop_start: float) -> Tuple[str, str]:
    import cv2
    import pytesseract

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Unable to read image: {image_path}")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2)
    threshold = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    height, width = threshold.shape[:2]
    crop_start = max(0, min(int(height * contact_crop_start), height))
    contact_region = threshold[crop_start:height, 0:width]

    whole_text = pytesseract.image_to_string(threshold, config="--psm 6")
    contact_text = pytesseract.image_to_string(contact_region, config="--psm 6")
    return whole_text, contact_text


def extract_text_from_docx(docx_path: Path) -> str:
    from docx import Document

    document = Document(str(docx_path))
    return "\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text.strip())


def extract_text(input_path: Path, contact_crop_start: float = DEFAULT_CONTACT_CROP_START) -> Tuple[str, str]:
    suffix = input_path.suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
        return extract_contact_text_from_image(input_path, contact_crop_start)
    if suffix == ".txt":
        text = input_path.read_text(encoding="utf-8")
        return text, text
    if suffix == ".docx":
        text = extract_text_from_docx(input_path)
        return text, text
    raise ValueError(f"Unsupported file type: {input_path.suffix}")


def get_websites(text: str) -> List[str]:
    pattern = r"(?:https?://)?(?:www\.)?[a-zA-Z0-9\-]+\.[a-zA-Z]{2,}"
    websites = re.findall(pattern, text.lower())
    return sorted(
        {
            website.replace("http://", "").replace("https://", "").replace("www.", "")
            for website in websites
        }
    )


def get_phones(text: str, region: str = "US") -> List[str]:
    import phonenumbers

    phones: List[str] = []
    for match in phonenumbers.PhoneNumberMatcher(text, region):
        phones.append(
            phonenumbers.format_number(
                match.number,
                phonenumbers.PhoneNumberFormat.E164,
            )
        )
    return sorted(set(phones))


def address_components_match(address: str, normalized_text: str) -> bool:
    street_number = re.search(r"\b\d{2,6}\b", address)
    zipcode = re.search(r"\b\d{5}\b", address)
    state_code = re.search(r"\b([A-Z]{2})\b", address)
    city_state_zip = re.search(r"([A-Za-z\s]+),?\s+([A-Z]{2})\s+\d{5}(?:-\d{4})?$", address)
    address_tokens = [
        token
        for token in re.split(r"[\s,]+", normalize(address))
        if len(token) > 2 and token not in {"ste", "suite", "road", "rd", "street", "st", "drive", "dr"}
    ]

    required_tokens = [token for token in address_tokens if not token.isdigit()]
    token_matches = sum(1 for token in required_tokens if token in normalized_text)
    has_street_number = street_number.group(0) in normalized_text if street_number else True
    has_zipcode = zipcode.group(0) in normalized_text if zipcode else True
    has_enough_address_terms = token_matches >= min(2, len(required_tokens)) if required_tokens else True

    city_state_short_match = False
    if city_state_zip:
        city_name = normalize(city_state_zip.group(1))
        state_abbrev = city_state_zip.group(2).lower()
        city_state_short_match = city_name in normalized_text and state_abbrev in normalized_text
    elif state_code:
        state_abbrev = state_code.group(1).lower()
        city_candidates = [token for token in address_tokens if token.isalpha() and len(token) > 2]
        for city_candidate in city_candidates[-2:]:
            if city_candidate in normalized_text and state_abbrev in normalized_text:
                city_state_short_match = True
                break

    return city_state_short_match or (has_street_number and has_zipcode and has_enough_address_terms)


def contains_phrase(text: str, phrase: str) -> bool:
    from rapidfuzz import fuzz

    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)
    if normalized_phrase in normalized_text:
        return True
    return fuzz.partial_ratio(normalized_phrase, normalized_text) >= 90


def infer_customer(
    text: str,
    websites: Sequence[str],
    customers: Dict[str, CustomerProfile],
) -> Optional[CustomerProfile]:
    from rapidfuzz import fuzz

    normalized_text = normalize(text)
    best_match: Optional[CustomerProfile] = None
    best_score = 0

    for customer in customers.values():
        score = 0
        if any(website in websites for website in customer.websites):
            score += 120

        for name in customer.searchable_names:
            score = max(score, fuzz.partial_ratio(normalize(name), normalized_text))

        if score > best_score:
            best_score = score
            best_match = customer

    if best_match and best_score >= NAME_MATCH_THRESHOLD:
        return best_match
    return None


def calculate_confidence(checks: Dict[str, bool]) -> float:
    weights = {
        "business_name_ok": 0.2,
        "business_type_ok": 0.1,
        "website_ok": 0.15,
        "services_ok": 0.15,
        "keywords_ok": 0.1,
        "locations_ok": 0.1,
        "phones_ok": 0.1,
        "addresses_ok": 0.1,
    }
    score = sum(weights[key] for key, passed in checks.items() if passed and key in weights)
    return round(score * 100, 2)


def build_suggestions(
    *,
    business_name_ok: bool,
    business_type_ok: bool,
    website_ok: bool,
    services_ok: bool,
    keywords_ok: bool,
    locations_ok: bool,
    phones_ok: bool,
    addresses_ok: bool,
    missing_services: List[str],
    missing_keywords: List[str],
) -> List[str]:
    suggestions: List[str] = []
    if not business_name_ok:
        suggestions.append("Add the exact business name to the post creative.")
    if not business_type_ok:
        suggestions.append("Mention the correct business category or service type in the post.")
    if not website_ok:
        suggestions.append("Add the correct website URL exactly as listed in the customer record.")
    if not services_ok and missing_services:
        suggestions.append(f"Include one or more target services: {', '.join(missing_services[:3])}.")
    if not keywords_ok and missing_keywords:
        suggestions.append(f"Add location-focused keywords such as: {', '.join(missing_keywords[:3])}.")
    if not locations_ok:
        suggestions.append("Add the correct location name for this customer.")
    if not phones_ok:
        suggestions.append("Add the correct phone number in the contact section.")
    if not addresses_ok:
        suggestions.append("Add the full matching business address.")
    return suggestions


def verify_customer(profile: CustomerProfile, full_text: str, contact_text: str) -> VerificationOutcome:
    normalized_full_text = normalize(full_text)
    detected_websites = get_websites(contact_text)
    detected_phones = get_phones(contact_text)
    notes: List[str] = []

    business_name_ok = any(contains_phrase(normalized_full_text, name) for name in profile.searchable_names)
    if not business_name_ok:
        notes.append(f"Business name mismatch. Expected one of: {', '.join(profile.searchable_names)}")
    business_type_ok = contains_phrase(normalized_full_text, profile.business_type) if profile.business_type else True
    if not business_type_ok and profile.business_type:
        notes.append(f"Business type mismatch. Expected: {profile.business_type}")
    website_ok = any(website in detected_websites for website in profile.websites) if profile.websites else True
    if not website_ok and profile.websites:
        notes.append(
            f"Website mismatch. Expected: {', '.join(profile.websites)} | Detected: {', '.join(detected_websites) or 'none'}"
        )

    matched_services = [service for service in profile.services if contains_phrase(normalized_full_text, service)]
    missing_services = [service for service in profile.services if service not in matched_services]
    services_ok = len(matched_services) > 0 if profile.services else True
    if not services_ok and missing_services:
        notes.append(f"Services missing. Expected one of: {', '.join(missing_services[:5])}")

    matched_keywords = [keyword for keyword in profile.target_keywords if contains_phrase(normalized_full_text, keyword)]
    missing_keywords = [keyword for keyword in profile.target_keywords if keyword not in matched_keywords]
    keywords_ok = len(matched_keywords) > 0 if profile.target_keywords else True
    if not keywords_ok and missing_keywords:
        notes.append(f"Keywords missing. Expected one of: {', '.join(missing_keywords[:5])}")

    location_name_checks: List[bool] = []
    phone_checks: List[bool] = []
    address_checks: List[bool] = []

    for index, location in enumerate(profile.locations, start=1):
        label = location.name or f"Location {index}"
        if location.name:
            current = contains_phrase(normalized_full_text, location.name)
            location_name_checks.append(current)
            if not current:
                notes.append(f"{label} name missing")
        if location.phone:
            current = location.phone in detected_phones
            phone_checks.append(current)
            if not current:
                notes.append(f"{label} phone mismatch. Expected: {location.phone} | Detected: {', '.join(detected_phones) or 'none'}")
        if location.address:
            current = address_components_match(location.address, normalized_full_text)
            address_checks.append(current)
            if not current:
                notes.append(f"{label} address mismatch. Expected: {location.address}")

    locations_ok = all(location_name_checks) if location_name_checks else True
    phones_ok = all(phone_checks) if phone_checks else True
    addresses_ok = all(address_checks) if address_checks else True

    checks = {
        "business_name_ok": business_name_ok,
        "business_type_ok": business_type_ok,
        "website_ok": website_ok,
        "services_ok": services_ok,
        "keywords_ok": keywords_ok,
        "locations_ok": locations_ok,
        "phones_ok": phones_ok,
        "addresses_ok": addresses_ok,
    }

    confidence_score = calculate_confidence(checks)
    if business_name_ok and website_ok and services_ok and keywords_ok and locations_ok and phones_ok and addresses_ok:
        overall_status = "PASS"
    elif confidence_score >= 60:
        overall_status = "REVIEW"
    else:
        overall_status = "FAIL"

    suggestions = build_suggestions(
        business_name_ok=business_name_ok,
        business_type_ok=business_type_ok,
        website_ok=website_ok,
        services_ok=services_ok,
        keywords_ok=keywords_ok,
        locations_ok=locations_ok,
        phones_ok=phones_ok,
        addresses_ok=addresses_ok,
        missing_services=missing_services,
        missing_keywords=missing_keywords,
    )

    return VerificationOutcome(
        customer=profile,
        overall_status=overall_status,
        confidence_score=confidence_score,
        full_text=full_text,
        contact_text=contact_text,
        detected_websites=detected_websites,
        detected_phones=detected_phones,
        business_name_ok=business_name_ok,
        business_type_ok=business_type_ok,
        website_ok=website_ok,
        services_ok=services_ok,
        keywords_ok=keywords_ok,
        locations_ok=locations_ok,
        phones_ok=phones_ok,
        addresses_ok=addresses_ok,
        matched_services=matched_services,
        missing_services=missing_services,
        matched_keywords=matched_keywords,
        missing_keywords=missing_keywords,
        notes=notes,
        suggestions=suggestions,
        failure_reason="; ".join(notes) if notes else None,
        error_message=None,
    )


def verify_input(
    input_path: Path,
    customers: Dict[str, CustomerProfile],
    requested_customer: Optional[CustomerProfile] = None,
    contact_crop_start: float = DEFAULT_CONTACT_CROP_START,
) -> VerificationOutcome:
    full_text, contact_text = extract_text(input_path, contact_crop_start)
    detected_websites = get_websites(contact_text)
    customer = requested_customer or infer_customer(full_text, detected_websites, customers)
    if customer is None:
        return VerificationOutcome(
            customer=None,
            overall_status="FAIL",
            confidence_score=0.0,
            full_text=full_text,
            contact_text=contact_text,
            detected_websites=detected_websites,
            detected_phones=get_phones(contact_text),
            business_name_ok=False,
            business_type_ok=False,
            website_ok=False,
            services_ok=False,
            keywords_ok=False,
            locations_ok=False,
            phones_ok=False,
            addresses_ok=False,
            matched_services=[],
            missing_services=[],
            matched_keywords=[],
            missing_keywords=[],
            notes=["Customer not recognized"],
            suggestions=["Add the correct customer name, website, and contact details to the post."],
            failure_reason="Customer not recognized",
            error_message=None,
        )
    return verify_customer(customer, full_text, contact_text)
