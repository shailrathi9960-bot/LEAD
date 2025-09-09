# Python Lead Scraping Agent

This project is a Python-based software agent for lead generation, built according to the specifications of the "Technical Blueprint for an AI-Generated Python Lead Scraping Agent".

The agent scrapes contact information (company names, emails, phone numbers, social media links) from a given list of website URLs. It uses a hybrid adaptive scraping strategy, starting with lightweight static requests and escalating to a full headless browser for JavaScript-heavy sites. It is designed to be resilient and ethical, with support for proxy rotation and `robots.txt` compliance.

## Setup and Installation

1.  **Clone the repository or download the source code.**

2.  **Install Python dependencies:**
    Navigate to the project directory in your terminal and run the following command to install the required libraries from `requirements.txt`:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Install Playwright browsers:**
    The Playwright library requires browser binaries to be installed. After installing the Python packages, run this command:
    ```bash
    playwright install
    ```
    This will download the necessary browser engines (Chromium, Firefox, WebKit).

## How to Run

1.  **Create an input file:**
    Create a text file (e.g., `urls.txt`) and add the website URLs you want to scrape, with one URL per line.
    ```
    http://example.com
    http://another-example.com
    ```

2.  **Run the agent:**
    Execute the `main.py` script from your terminal, passing the path to your URL file as an argument.

    ```bash
    python main.py urls.txt
    ```

The agent will start the scraping process. It will first attempt to build a pool of working proxies, which may take a few minutes. It will then proceed to scrape each URL, providing progress updates in the console.

## Output

The extracted lead information will be saved in a CSV file named `leads.csv` in the same directory. The file will contain the following columns: `URL`, `CompanyName`, `Emails`, `PhoneNumbers`, and `SocialLinks`.
