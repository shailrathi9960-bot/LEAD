import argparse
import asyncio
from typing import List

from fake_useragent import UserAgent

from proxy_manager import ProxyManager
from scraper import Scraper
from utils import save_to_csv

def read_urls_from_file(filepath: str) -> List[str]:
    """Reads a list of URLs from a text file, one URL per line."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"Error: Input file not found at {filepath}")
        return []

async def main(url_filepath: str):
    """
    Main function to orchestrate the lead scraping process.
    """
    print("Starting the lead scraping agent...")

    # 1. Initialize core components
    # The blueprint requires the use of free proxies, which can be very slow.
    # The ProxyManager will try to find working ones.
    print("Initializing Proxy Manager and finding live proxies...")
    proxy_manager = ProxyManager()
    await proxy_manager.update_proxy_pool()

    if proxy_manager.get_pool_size() == 0:
        print("Warning: No live proxies found. The scraper will run without proxies.")
        print("This is not recommended for scraping at scale as it may lead to IP blocks.")

    # Initialize User-Agent rotator and the main scraper
    try:
        user_agent = UserAgent()
    except Exception:
        # Fallback if the fake-useragent service is down
        print("Could not fetch fresh user-agents. Using a fallback.")
        user_agent = type('obj', (object,), {'random': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'})()


    scraper = Scraper(proxy_manager=proxy_manager, user_agent=user_agent)

    # 2. Read target URLs
    urls_to_scrape = read_urls_from_file(url_filepath)
    if not urls_to_scrape:
        print("No URLs to scrape. Exiting.")
        return

    print(f"Found {len(urls_to_scrape)} URLs to process.")

    # 3. Orchestrate scraping process
    all_leads = []
    for url in urls_to_scrape:
        print("-" * 50)
        print(f"Processing URL: {url}")

        # NOTE: Sitemap Intelligence Enhancement
        # As per the blueprint, a more advanced version would use get_sitemap_urls()
        # to build a prioritized queue of pages to crawl for each domain.
        # For this implementation, we will scrape the provided URLs directly.
        # Example enhancement:
        # sitemap_urls = scraper.get_sitemap_urls(url)
        # prioritized_urls = [u for u in sitemap_urls if any(k in u for k in ['contact', 'about'])]
        # ... and then scrape those URLs as well.

        lead_data = scraper.scrape_url(url)
        if lead_data:
            all_leads.append(lead_data)
            print(f"Successfully extracted data from {url}.")
        else:
            print(f"Could not extract any lead data from {url}.")

    # 4. Save results
    if all_leads:
        save_to_csv(all_leads, "leads.csv")
    else:
        print("Scraping finished. No leads were collected.")

    print("Lead scraping process complete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="A Python agent for scraping lead information from a list of websites.",
        epilog="Example: python main.py urls.txt"
    )
    parser.add_argument(
        "url_file",
        type=str,
        help="Path to a text file containing the URLs to scrape (one URL per line)."
    )

    args = parser.parse_args()

    # Run the main async function
    asyncio.run(main(args.url_file))
