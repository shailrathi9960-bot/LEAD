import re
from typing import Dict, Set, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

# Regex patterns from the blueprint
EMAIL_REGEX = r'[\w.+-]+@[\w-]+\.[\w.-]+'
# A more inclusive phone regex for North American numbers
PHONE_REGEX = r'\(?\b[2-9][0-9]{2}\)?[-. ]?[2-9][0-9]{2}[-. ]?[0-9]{4}\b'
SOCIAL_MEDIA_DOMAINS = ["linkedin.com", "twitter.com", "facebook.com", "github.com"]

class Extractor:
    """
    Extracts contact information from HTML content using a hierarchical strategy.

    This class implements the multi-modal extraction logic defined in the technical
    blueprint, moving from high-reliability semantic data to lower-reliability
    pattern matching.
    """

    def __init__(self, soup: BeautifulSoup, base_url: str):
        """
        Initializes the Extractor.

        Args:
            soup (BeautifulSoup): The parsed HTML content of the page.
            base_url (str): The base URL of the page, for resolving relative links.
        """
        self.soup = soup
        self.base_url = base_url
        self.extracted_data: Dict[str, Set[str]] = {
            "Emails": set(),
            "PhoneNumbers": set(),
            "SocialLinks": set(),
        }
        self.company_name: Optional[str] = None

    def extract(self) -> Dict[str, str]:
        """
        Orchestrates the full extraction process.

        Returns:
            A dictionary containing the extracted lead information, with
            multi-value fields joined into comma-separated strings.
        """
        # The order of these calls is important, as per the hierarchy
        self._extract_schema_data()
        self._extract_structural_data()
        self._extract_regex_data()

        # Try to find a company name if not found in schema
        if not self.company_name:
            self.company_name = self._extract_company_name()

        # Format the output as specified
        return {
            "URL": self.base_url,
            "CompanyName": self.company_name or "Not Found",
            "Emails": ",".join(sorted(self.extracted_data["Emails"])),
            "PhoneNumbers": ",".join(sorted(self.extracted_data["PhoneNumbers"])),
            "SocialLinks": ",".join(sorted(self.extracted_data["SocialLinks"])),
        }

    def _extract_schema_data(self) -> None:
        """Tier 1: Extracts data from Schema.org microdata."""
        # Find all items that could represent an organization or contact point
        scoped_items = self.soup.find_all(attrs={"itemscope": True})
        for item in scoped_items:
            item_type = item.get("itemtype", "")
            if "Organization" in item_type or "Person" in item_type or "ContactPoint" in item_type:
                if not self.company_name:
                    name_tag = item.find(attrs={"itemprop": "name"})
                    if name_tag:
                        self.company_name = name_tag.get_text(strip=True) or name_tag.get("content", "").strip()

                email_tag = item.find(attrs={"itemprop": "email"})
                if email_tag:
                    self.extracted_data["Emails"].add(email_tag.get_text(strip=True) or email_tag.get("href", "").replace("mailto:", "").strip())

                phone_tag = item.find(attrs={"itemprop": "telephone"})
                if phone_tag:
                    self.extracted_data["PhoneNumbers"].add(phone_tag.get_text(strip=True))

    def _extract_structural_data(self) -> None:
        """Tier 2: Extracts data using common HTML structural patterns."""
        # Email links
        for a_tag in self.soup.select('a[href^="mailto:"]'):
            email = a_tag["href"].replace("mailto:", "").strip()
            if email:
                self.extracted_data["Emails"].add(email)

        # Phone links
        for a_tag in self.soup.select('a[href^="tel:"]'):
            phone = a_tag["href"].replace("tel:", "").strip()
            if phone:
                self.extracted_data["PhoneNumbers"].add(phone)

        # Social media links
        for domain in SOCIAL_MEDIA_DOMAINS:
            for a_tag in self.soup.select(f'a[href*="{domain}"]'):
                url = a_tag.get("href")
                if url:
                    # Resolve relative URLs
                    full_url = urljoin(self.base_url, url)
                    self.extracted_data["SocialLinks"].add(full_url)

    def _extract_regex_data(self) -> None:
        """Tier 3: Extracts data by matching regex patterns in the text."""
        # To avoid over-matching in script/style tags
        for element in self.soup(["script", "style"]):
            element.decompose()

        page_text = self.soup.get_text(" ", strip=True)

        # Emails
        found_emails = re.findall(EMAIL_REGEX, page_text)
        self.extracted_data["Emails"].update(found_emails)

        # Phone numbers
        found_phones = re.findall(PHONE_REGEX, page_text)
        self.extracted_data["PhoneNumbers"].update(found_phones)

    def _extract_company_name(self) -> Optional[str]:
        """Attempts to find the company name from the <title> tag as a fallback."""
        if self.soup.title and self.soup.title.string:
            title_text = self.soup.title.string.strip()
            # Common patterns: "Contact Us - CompanyName", "CompanyName | About"
            # We can split by common separators and take the longest part, or the first part.
            # This is a heuristic and might need refinement.
            separators = ['|', '-', '–', '::']
            for sep in separators:
                if sep in title_text:
                    parts = [p.strip() for p in title_text.split(sep)]
                    # Often the company name is the first part, or the longest part
                    return parts[0] if len(parts[0]) > len(parts[-1]) else parts[-1]
            return title_text # If no separator, the whole title might be the name
        return None
