import time
import random
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser
from typing import Optional, Dict, Any, List

import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
from playwright.sync_api import sync_playwright, Error as PlaywrightError
import xml.etree.ElementTree as ET

from proxy_manager import ProxyManager
from extractor import Extractor

# Constants
REQUEST_TIMEOUT = 15
DEFAULT_CRAWL_DELAY = (1, 3) # Min/max seconds for random delay

class Scraper:
    """
    Core scraping agent that handles fetching, parsing, and data extraction.

    Implements the hybrid adaptive scraping strategy, robots.txt compliance,
    and sitemap intelligence as outlined in the technical blueprint.
    """
    def __init__(self, proxy_manager: ProxyManager, user_agent: UserAgent):
        """
        Initializes the Scraper.

        Args:
            proxy_manager (ProxyManager): The instance for managing proxies.
            user_agent (UserAgent): The instance for generating user agents.
        """
        self.proxy_manager = proxy_manager
        self.user_agent = user_agent
        self.robot_parsers: Dict[str, RobotFileParser] = {}

    def _get_robot_parser(self, url: str) -> RobotFileParser:
        """
        Retrieves and parses the robots.txt file for a given domain.
        Caches the parser object to avoid re-fetching for the same domain.
        """
        domain = urlparse(url).scheme + "://" + urlparse(url).netloc
        if domain in self.robot_parsers:
            return self.robot_parsers[domain]

        robots_url = urljoin(domain, "robots.txt")
        print(f"Fetching robots.txt from: {robots_url}")
        parser = RobotFileParser()
        parser.set_url(robots_url)
        try:
            parser.read()
            self.robot_parsers[domain] = parser
        except Exception as e:
            print(f"Could not fetch or parse robots.txt for {domain}: {e}")
            # If we can't parse it, assume we can crawl anything.
            parser.allow_all = True
            self.robot_parsers[domain] = parser

        return parser

    def get_sitemap_urls(self, url: str) -> List[str]:
        """
        Parses the robots.txt for a domain and extracts sitemap URLs.
        """
        parser = self._get_robot_parser(url)
        sitemaps = parser.sitemaps
        if not sitemaps:
            return []

        all_sitemap_urls = []
        for sitemap_url in sitemaps:
            try:
                response = requests.get(sitemap_url, timeout=REQUEST_TIMEOUT)
                if response.status_code == 200:
                    tree = ET.fromstring(response.content)
                    # XML namespace is common in sitemaps
                    namespace = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
                    for loc in tree.findall('s:url/s:loc', namespace):
                        all_sitemap_urls.append(loc.text)
            except Exception as e:
                print(f"Failed to parse sitemap {sitemap_url}: {e}")
        return all_sitemap_urls

    def _can_fetch(self, url: str) -> bool:
        """Checks if a URL is allowed to be crawled based on robots.txt."""
        parser = self._get_robot_parser(url)
        return parser.can_fetch(self.user_agent.random, url)

    def scrape_url(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Scrapes a single URL using the hybrid adaptive strategy.

        Args:
            url (str): The URL to scrape.

        Returns:
            A dictionary of extracted data, or None if scraping fails or is disallowed.
        """
        if not self._can_fetch(url):
            print(f"Skipping disallowed URL: {url}")
            return None

        # Apply crawl delay
        delay = self._get_robot_parser(url).crawl_delay(self.user_agent.random) or random.uniform(*DEFAULT_CRAWL_DELAY)
        print(f"Waiting for {delay:.2f} seconds before scraping...")
        time.sleep(delay)

        # Tier 1: Static scrape with Requests
        print(f"Attempting static scrape for: {url}")
        html_content = self._fetch_static(url)

        if html_content:
            soup = BeautifulSoup(html_content, "lxml")
            extractor = Extractor(soup, url)
            data = extractor.extract()
            # If we found an email or phone, we consider it a success
            if data["Emails"] or data["PhoneNumbers"]:
                print(f"Success with static scrape for: {url}")
                return data

        # Tier 2: Escalate to dynamic scrape with Playwright
        print(f"Static scrape failed or found nothing. Escalating to dynamic scrape for: {url}")
        html_content = self._fetch_dynamic(url)

        if html_content:
            soup = BeautifulSoup(html_content, "lxml")
            extractor = Extractor(soup, url)
            data = extractor.extract()
            print(f"Success with dynamic scrape for: {url}")
            return data

        print(f"Failed to scrape data from {url} using all methods.")
        return None

    def _fetch_static(self, url: str, retries: int = 3) -> Optional[str]:
        """Fetches URL content using requests."""
        for attempt in range(retries):
            proxy = self.proxy_manager.get_random_proxy()
            headers = {"User-Agent": self.user_agent.random}
            proxies = {"http": proxy, "https": proxy} if proxy else {}

            try:
                response = requests.get(url, headers=headers, proxies=proxies, timeout=REQUEST_TIMEOUT)
                response.raise_for_status()
                return response.text
            except requests.RequestException as e:
                print(f"Static fetch attempt {attempt + 1}/{retries} failed for {url} with proxy {proxy}: {e}")
                if proxy:
                    self.proxy_manager.remove_proxy(proxy)
                time.sleep(2) # Wait a bit before retrying
        return None

    def _fetch_dynamic(self, url: str, retries: int = 3) -> Optional[str]:
        """Fetches URL content using Playwright."""
        for attempt in range(retries):
            proxy = self.proxy_manager.get_random_proxy()

            try:
                with sync_playwright() as p:
                    browser_args = []
                    if proxy:
                        browser_args.append(f"--proxy-server={proxy}")

                    browser = p.chromium.launch(headless=True, args=browser_args)
                    context = browser.new_context(user_agent=self.user_agent.random)
                    page = context.new_page()
                    page.goto(url, timeout=60000, wait_until='domcontentloaded')
                    # Add a small wait for dynamic content to potentially load
                    page.wait_for_timeout(5000)
                    content = page.content()
                    browser.close()
                    return content
            except PlaywrightError as e:
                print(f"Dynamic fetch attempt {attempt + 1}/{retries} failed for {url} with proxy {proxy}: {e}")
                if proxy:
                    self.proxy_manager.remove_proxy(proxy)
                time.sleep(2)
        return None
