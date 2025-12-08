# scraper.py
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import re

def find_terms_url(base_url):
    """
    Find likely Terms & Conditions or Privacy Policy link.
    """
    if not base_url.startswith("http"):
        base_url = "https://" + base_url

    try:
        res = requests.get(base_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        links = [urljoin(base_url, a["href"]) for a in soup.find_all("a", href=True)]
        patterns = ["terms", "condition", "privacy", "policy", "legal"]

        for link in links:
            if any(re.search(p, link, re.I) for p in patterns):
                return link
        return None

    except Exception as e:
        print(f"[ERROR] Could not fetch links: {e}")
        return None


def extract_paragraphs_from_url(url):
    """
    Return a list of paragraph-like text blocks from a webpage.
    Prefer actual <p> tags; if none found, fall back to splitting the visible
    text by two or more newlines or by sentences if necessary.
    """
    try:
        print(f"DEBUG: Fetching {url}...")
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}, timeout=15)
        print(f"DEBUG: Status Code: {res.status_code}")
        
        if res.status_code in [403, 401]:
            print(f"❌ Access Denied (Status {res.status_code}). The website might be blocking scrapers.")
            return []
            
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        paragraphs = []

        # Prefer real <p> tags
        for p in soup.find_all("p"):
            text = " ".join(p.stripped_strings)
            if text:
                paragraphs.append(text)

        # If no <p> tags, try some common block-level tags
        if not paragraphs:
            for tag_name in ("div", "section", "article"):
                for tag in soup.find_all(tag_name):
                    text = " ".join(tag.stripped_strings)
                    if text and len(text.split()) > 20:  # avoid tiny blocks
                        paragraphs.append(text)

        # Final fallback: split the visible text by double newlines or by length
        if not paragraphs:
            visible = "\n".join(soup.stripped_strings)
            # split on two or more newlines
            raw_pars = [p.strip() for p in re.split(r"\n{2,}", visible) if p.strip()]
            if raw_pars:
                paragraphs = raw_pars

        # As a last resort, split the single long text into chunks of ~200-400 words
        if not paragraphs:
            visible = " ".join(soup.stripped_strings)
            words = visible.split()
            chunk_size = 300
            paragraphs = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]

        return paragraphs
    except Exception as e:
        print(f"[ERROR] Could not extract paragraphs: {e}")
        return []


def extract_sections_from_url(url):
    """
    Extract content organized by sections/headings for section-aware chunking.
    Returns a list of {"heading": str, "content": str} dicts.
    """
    try:
        print(f"DEBUG: Fetching sections from {url}...")
        res = requests.get(
            url, 
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}, 
            timeout=15
        )
        
        if res.status_code in [403, 401]:
            print(f"❌ Access Denied (Status {res.status_code}).")
            return []
            
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        # Remove non-content elements
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
            tag.decompose()

        sections = []
        current_heading = "Introduction"  # Default heading for content before first heading
        current_content = []

        # Find the main content area
        main_content = soup.find("main") or soup.find("article") or soup.find("div", {"class": re.compile(r"content|policy|terms", re.I)}) or soup.body

        if not main_content:
            print("⚠ Could not find main content area, falling back to paragraphs")
            return []

        # Process elements in order
        for element in main_content.find_all(["h1", "h2", "h3", "h4", "p", "li", "div"]):
            if element.name in ["h1", "h2", "h3", "h4"]:
                # Save previous section if it has content
                if current_content:
                    content_text = " ".join(current_content)
                    if len(content_text.strip()) > 50:
                        sections.append({
                            "heading": current_heading,
                            "content": content_text.strip()
                        })
                
                # Start new section
                current_heading = " ".join(element.stripped_strings) or "Untitled Section"
                current_content = []
            
            elif element.name in ["p", "li"]:
                text = " ".join(element.stripped_strings)
                if text and len(text) > 20:
                    current_content.append(text)
            
            elif element.name == "div":
                # Only process divs that don't contain other block elements
                if not element.find(["h1", "h2", "h3", "h4", "p", "div"]):
                    text = " ".join(element.stripped_strings)
                    if text and len(text) > 50:
                        current_content.append(text)

        # Don't forget the last section
        if current_content:
            content_text = " ".join(current_content)
            if len(content_text.strip()) > 50:
                sections.append({
                    "heading": current_heading,
                    "content": content_text.strip()
                })

        print(f"✅ Extracted {len(sections)} sections")
        return sections

    except Exception as e:
        print(f"[ERROR] Could not extract sections: {e}")
        return []

def get_terms_text(base_url):
    """
    Main function — find and extract T&C text with paragraphs separated.
    Handles both direct policy links and base URLs by searching for links.
    """
    # 1. Check if the provided URL looks like a policy itself or if user wants direct access
    lower_url = base_url.lower()
    is_direct_candidate = any(x in lower_url for x in ["terms", "privacy", "policy", "condition", "legal"])
    
    terms_url = None
    paragraphs = []

    if is_direct_candidate:
        print(f"ℹ URL looks like a direct policy link: {base_url}")
        target_url = base_url if base_url.startswith("http") else "https://" + base_url
        paragraphs = extract_paragraphs_from_url(target_url)
        if paragraphs and len(paragraphs) > 2: # Heuristic: if we got meaningful content
            terms_url = target_url
            print(f"✅ Successfully scraped direct link: {terms_url}")
            return terms_url, paragraphs
        else:
            print("⚠ Direct link scrape yielded insufficient data. Trying to find sub-links...")

    # 2. If not direct or direct failed, try to find a link from the base URL
    if not terms_url:
        terms_url = find_terms_url(base_url)
    
    # 3. If found via search, scrape it
    if terms_url:
        print(f"✅ Found policy link: {terms_url}")
        paragraphs = extract_paragraphs_from_url(terms_url)
    else:
        # Fallback: maybe the base URL *was* the content but didn't match keywords?
        # Only try if we haven't tried it as a direct candidate yet
        if not is_direct_candidate:
           print("⚠ No specific policy link found. Attempting to scrape the base URL as a fallback...")
           target_url = base_url if base_url.startswith("http") else "https://" + base_url
           paragraphs = extract_paragraphs_from_url(target_url)
           if paragraphs:
               terms_url = target_url
               print(f"✅ Scraped content from base URL: {terms_url}")
           else:
               print("❌ No content found on base URL either.")
    
    if not terms_url:
        print("⚠ No terms page or content found.")
        return None, []

    return terms_url, paragraphs


if __name__ == "__main__":
    site = input("Enter a website: ")
    url, paragraphs = get_terms_text(site)
    
    if url and paragraphs:
        total_words = sum(len(p.split()) for p in paragraphs)
        print(f"\nExtracted {total_words} words in {len(paragraphs)} paragraphs from {url}")

        # Save paragraph chunks to file
        par_out = "extracted_terms_paragraphs.txt"
        try:
            with open(par_out, "w", encoding="utf-8") as f:
                for i, p in enumerate(paragraphs, start=1):
                    f.write(p)
                    f.write("\n\n")
            print(f"Saved {len(paragraphs)} paragraph chunks to: {par_out}")
        except Exception as e:
            print(f"[ERROR] Could not save paragraph chunks: {e}")
    else:
        print("No content was extracted.")