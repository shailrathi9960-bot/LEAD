import asyncio
import random
from typing import List, Optional, Set

import aiohttp
import requests
from bs4 import BeautifulSoup

# A reliable site for testing proxy connectivity and IP address
TEST_URL = "http://httpbin.org/ip"
# Timeout for testing each proxy in seconds
PROXY_TEST_TIMEOUT = 10

class ProxyManager:
    """
    Manages a pool of free proxies for web scraping.

    This class handles fetching proxies from a public source, testing their
    viability, and providing them for use in scraping tasks. It is designed
    to handle the unreliability of free proxies.
    """
    def __init__(self, proxy_source_url: str = "https://www.free-proxy-list.net/"):
        """
        Initializes the ProxyManager.

        Args:
            proxy_source_url (str): The URL of the website to scrape for free proxies.
        """
        self.proxy_source_url = proxy_source_url
        self._live_proxies: Set[str] = set()
        self._testing_lock = asyncio.Lock()

    async def _fetch_proxies_from_source(self) -> List[str]:
        """
        Fetches a list of potential proxies from the source URL.
        This is a synchronous method that will be run in an executor.
        """
        print(f"Fetching proxies from {self.proxy_source_url}...")
        try:
            response = requests.get(self.proxy_source_url, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, "lxml")
            proxies = []
            table = soup.find("table", class_="table-striped")
            rows = table.find("tbody").find_all("tr")
            for row in rows:
                cols = row.find_all("td")
                # We are looking for elite proxies that support HTTPS
                if len(cols) > 6 and cols[4].text.strip() == "elite proxy" and cols[6].text.strip() == "yes":
                    ip = cols[0].text.strip()
                    port = cols[1].text.strip()
                    proxies.append(f"http://{ip}:{port}")
            print(f"Found {len(proxies)} potential HTTPS proxies.")
            return proxies
        except requests.RequestException as e:
            print(f"Error fetching proxy list: {e}")
            return []

    async def _test_proxy(self, session: aiohttp.ClientSession, proxy: str) -> Optional[str]:
        """
        Tests a single proxy's connectivity.

        Args:
            session (aiohttp.ClientSession): The client session to use for the test.
            proxy (str): The proxy URL to test (e.g., 'http://123.45.67.89:8080').

        Returns:
            The proxy URL if the test is successful, otherwise None.
        """
        try:
            async with session.get(TEST_URL, proxy=proxy, timeout=PROXY_TEST_TIMEOUT) as response:
                if response.status == 200:
                    # Further check if the response is a valid JSON from httpbin
                    await response.json()
                    print(f"Proxy is live: {proxy}")
                    return proxy
        except (aiohttp.ClientError, asyncio.TimeoutError, Exception) as e:
            # This proxy is considered dead, ignore it.
            pass
        return None

    async def update_proxy_pool(self) -> None:
        """
        Updates the pool of live proxies by fetching and testing them.
        This is the main public method to populate the proxy manager.
        """
        async with self._testing_lock:
            # Prevent concurrent updates
            if self._live_proxies:
                print("Proxy pool already populated. Skipping update.")
                return

            loop = asyncio.get_event_loop()
            # Run the synchronous fetch method in a thread pool executor
            potential_proxies = await loop.run_in_executor(
                None, self._fetch_proxies_from_source
            )

            if not potential_proxies:
                print("Could not fetch any potential proxies. Aborting update.")
                return

            print(f"Testing {len(potential_proxies)} proxies...")
            conn = aiohttp.TCPConnector(ssl=False, limit_per_host=100, limit=100)
            async with aiohttp.ClientSession(connector=conn) as session:
                tasks = [self._test_proxy(session, proxy) for proxy in potential_proxies]
                results = await asyncio.gather(*tasks)

            # Filter out None values (failed tests) and update the live pool
            self._live_proxies = {p for p in results if p is not None}
            print(f"Proxy pool updated. Found {len(self._live_proxies)} live proxies.")

    def get_random_proxy(self) -> Optional[str]:
        """
        Returns a random proxy from the live pool.

        Returns:
            A proxy URL string, or None if the pool is empty.
        """
        if not self._live_proxies:
            print("Warning: Proxy pool is empty.")
            return None
        return random.choice(list(self._live_proxies))

    def remove_proxy(self, proxy: str) -> None:
        """
        Removes a specific proxy from the live pool, e.g., after a request failure.

        Args:
            proxy (str): The proxy URL to remove.
        """
        if proxy in self._live_proxies:
            self._live_proxies.remove(proxy)
            print(f"Removed dead proxy: {proxy}. {len(self._live_proxies)} remaining.")

    def get_pool_size(self) -> int:
        """Returns the number of live proxies in the pool."""
        return len(self._live_proxies)
