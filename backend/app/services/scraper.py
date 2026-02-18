import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from urllib.parse import urljoin, urlparse
from app.models.schemas import ScrapedData
import ssl
import certifi


class WebScraper:
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    async def scrape(self, url: str) -> ScrapedData:
        async with httpx.AsyncClient(
            timeout=self.timeout, follow_redirects=True, verify=False
        ) as client:
            response = await client.get(url, headers=self.headers)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "lxml")

            title = self._extract_title(soup)
            description = self._extract_description(soup)
            content = self._extract_content(soup)
            images = self._extract_images(soup, url)
            metadata = self._extract_metadata(soup)

            return ScrapedData(
                url=url,
                title=title,
                description=description,
                content=content,
                images=images,
                metadata=metadata,
                scraped_at=datetime.utcnow(),
            )

    def _extract_title(self, soup: BeautifulSoup) -> str:
        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True)

        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            return og_title["content"]

        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)

        return ""

    def _extract_description(self, soup: BeautifulSoup) -> Optional[str]:
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            return meta_desc["content"]

        og_desc = soup.find("meta", property="og:description")
        if og_desc and og_desc.get("content"):
            return og_desc["content"]

        return None

    def _extract_content(self, soup: BeautifulSoup) -> str:
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()

        main_content = (
            soup.find("main")
            or soup.find("article")
            or soup.find("div", class_=re.compile(r"(content|main|post|article)", re.I))
        )

        if main_content:
            text = main_content.get_text(separator="\n", strip=True)
        else:
            text = soup.get_text(separator="\n", strip=True)

        lines = [line.strip() for line in text.split("\n") if line.strip()]
        return "\n".join(lines)

    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        images = []

        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
            if src:
                if src.startswith("//"):
                    src = "https:" + src
                elif src.startswith("/"):
                    src = urljoin(base_url, src)
                elif not src.startswith(("http://", "https://")):
                    continue

                alt = img.get("alt", "")
                if self._is_relevant_image(src, alt):
                    images.append(src)

        og_image = soup.find("meta", property="og:image")
        if og_image and og_image.get("content"):
            img_url = og_image["content"]
            if img_url not in images:
                images.insert(0, img_url)

        return images[:20]

    def _is_relevant_image(self, src: str, alt: str) -> bool:
        skip_patterns = [
            "logo",
            "icon",
            "avatar",
            "profile",
            "thumb",
            "pixel",
            "tracking",
            "analytics",
            "spacer",
            "loading",
            "placeholder",
            "banner",
            "ad-",
        ]

        src_lower = src.lower()
        alt_lower = alt.lower()

        for pattern in skip_patterns:
            if pattern in src_lower or pattern in alt_lower:
                return False

        return True

    def _extract_metadata(self, soup: BeautifulSoup) -> Dict[str, Any]:
        metadata = {}

        for meta in soup.find_all("meta"):
            name = meta.get("name") or meta.get("property") or meta.get("itemprop")
            content = meta.get("content")

            if name and content:
                metadata[name] = content

        json_ld = soup.find("script", type="application/ld+json")
        if json_ld:
            try:
                import json

                metadata["json_ld"] = json.loads(json_ld.string)
            except:
                pass

        return metadata
