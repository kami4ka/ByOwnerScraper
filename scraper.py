import json
import logging
import os
import time
from typing import Dict, List, Optional
from urllib.parse import urlencode

import requests

from config import (
    SCRAPINGANT_API_URL,
    BYOWNER_BASE_URL,
    PROXY_COUNTRY,
    BROWSER,
    DEFAULT_TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
)
from models import RentalListing
from utils import format_address, parse_lot_size, truncate_description, safe_float

logger = logging.getLogger(__name__)


class ByOwnerScraper:
    def __init__(
        self,
        api_key: str,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        self.api_key = api_key or os.environ.get("SCRAPINGANT_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "ScrapingAnt API key required. Set SCRAPINGANT_API_KEY env var or use --api-key."
            )
        self.timeout = timeout
        self.session = requests.Session()

    def _build_page_url(self, state: str, city: str, page: int = 1) -> str:
        """Build the ByOwner listing page URL."""
        base = f"{BYOWNER_BASE_URL}/{state}/{city}"
        if page > 1:
            base = f"{base}/page-{page}"
        return base

    def _build_post_body(
        self,
        min_lat: float,
        max_lat: float,
        min_lon: float,
        max_lon: float,
        property_types: Optional[List[str]] = None,
        **filters,
    ) -> str:
        """Build the POST form body for the ByOwner AJAX search.

        The AJAX endpoint requires specific flags and geographic bounds.
        Note: drag_request and is_drag_or_zoom must NOT be set for pagination
        to work correctly via the URL path.
        """
        params = {
            "filter_request": "1",
            "is_ajax_request": "1",
            "max_latitude": str(max_lat),
            "max_longitude": str(max_lon),
            "min_latitude": str(min_lat),
            "min_longitude": str(min_lon),
        }

        if property_types:
            params["property-type"] = ",".join(property_types)

        # Optional filters
        filter_map = {
            "min_price": "min-price",
            "max_price": "max-price",
            "min_bedrooms": "min-bedrooms",
            "max_bedrooms": "max-bedrooms",
            "min_bathrooms": "min-bathrooms",
            "max_bathrooms": "max-bathrooms",
            "min_sqft": "min-sqft",
            "max_sqft": "max-sqft",
        }
        for key, param_name in filter_map.items():
            value = filters.get(key)
            if value is not None:
                params[param_name] = str(value)

        return urlencode(params)

    def _fetch_page(self, url: str, post_body: str) -> Optional[Dict]:
        """Fetch a page via ScrapingAnt POST and return parsed JSON."""
        sa_params = {
            "url": url,
            "x-api-key": self.api_key,
            "browser": BROWSER,
            "proxy_country": PROXY_COUNTRY,
        }

        headers = {
            "ant-Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "ant-X-Requested-With": "XMLHttpRequest",
            "ant-Origin": "https://www.byowner.com",
            "ant-Referer": "https://www.byowner.com/",
            "Content-Type": "application/x-www-form-urlencoded",
        }

        for attempt in range(MAX_RETRIES):
            try:
                logger.debug(f"Fetching (attempt {attempt + 1}): {url}")
                response = self.session.post(
                    SCRAPINGANT_API_URL,
                    params=sa_params,
                    headers=headers,
                    data=post_body,
                    timeout=self.timeout,
                )

                if response.status_code == 429:
                    wait = RETRY_DELAY * (2 ** attempt)
                    logger.warning(f"Rate limited (429). Waiting {wait}s...")
                    time.sleep(wait)
                    continue

                response.raise_for_status()
                data = json.loads(response.text)
                return data

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {e}")
                logger.debug(f"Response text: {response.text[:500]}")
                return None
            except requests.exceptions.RequestException as e:
                logger.warning(
                    f"Attempt {attempt + 1}/{MAX_RETRIES} failed: {e}"
                )
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                else:
                    logger.error(f"All {MAX_RETRIES} attempts failed for {url}")
                    return None

        return None

    def _parse_listings(self, data: Dict) -> List[RentalListing]:
        """Extract RentalListing objects from ByOwner API JSON response.

        Uses the 'get_properties' array which contains paginated listing data.
        """
        items = data.get("get_properties", [])
        listings = []

        for item in items:
            try:
                listing = RentalListing(
                    property_id=item.get("rpm_property_meta_id", ""),
                    mls_id=item.get("rpm_mls_id", ""),
                    property_type=item.get("rpm_property_type", ""),
                    secondary_type=item.get("rpm_secondary_property_type", ""),
                    address=format_address(item),
                    city=item.get("rpm_city", "") or item.get("c_city_name", "") or "",
                    state=item.get("r_region_code", "") or item.get("rpm_state", "") or "",
                    zip_code=item.get("rpm_zipcode", ""),
                    county=item.get("rpm_county", ""),
                    price=item.get("rpm_list_price", ""),
                    bedrooms=item.get("rpm_total_bedrooms", ""),
                    bathrooms=item.get("rpm_total_bathrooms", ""),
                    sqft=item.get("rpm_sqft_living", ""),
                    lot_size=parse_lot_size(item.get("rpm_display_lotsize", "")),
                    year_built=item.get("rpm_year_bulit", ""),
                    lat=safe_float(item.get("rpm_geo_latitude")),
                    lon=safe_float(item.get("rpm_geo_longitude")),
                    url=item.get("rpm_property_address_url", ""),
                    image_url=item.get("rpm_primary_image_url", ""),
                    description=truncate_description(item.get("rpm_public_remark", "")),
                    status=item.get("rpm_property_status", ""),
                    listing_office=item.get("rpm_listing_office", ""),
                    mls_source=item.get("rpm_origin_system_name", ""),
                    last_updated=item.get("rpm_mls_update_datetime", ""),
                )
                listings.append(listing)
            except Exception as e:
                logger.warning(f"Failed to parse listing: {e}")
                continue

        return listings

    def scrape(
        self,
        state: str,
        city: str,
        min_lat: float,
        max_lat: float,
        min_lon: float,
        max_lon: float,
        property_types: Optional[List[str]] = None,
        page: int = 1,
        max_pages: int = 0,
        **filters,
    ) -> List[RentalListing]:
        """Scrape ByOwner rental listings with pagination.

        Pagination is page-based via the URL path (/page-N).
        The POST body contains geographic bounds and filters.
        """
        post_body = self._build_post_body(
            min_lat, max_lat, min_lon, max_lon, property_types, **filters
        )

        all_listings = []
        current_page = page

        while True:
            url = self._build_page_url(state, city, current_page)
            logger.info(f"Fetching page {current_page}")

            data = self._fetch_page(url, post_body)
            if not data:
                logger.error("Failed to fetch data, stopping.")
                break

            listings = self._parse_listings(data)
            if not listings:
                logger.info("No more listings found, stopping.")
                break

            all_listings.extend(listings)

            # Extract pagination info
            pagination = data.get("pagination", {})
            pag_info = pagination.get("info", {})
            total_pages = pag_info.get("totalPages", 1)
            total_properties = pagination.get("total_properties", 0)

            logger.info(
                f"Page {current_page}/{total_pages}: got {len(listings)} listings "
                f"(total so far: {len(all_listings)}/{total_properties})"
            )

            if current_page >= total_pages:
                logger.info("Reached last page.")
                break

            if max_pages > 0 and (current_page - page + 1) >= max_pages:
                logger.info(f"Reached max pages limit ({max_pages}).")
                break

            current_page += 1

        logger.info(f"Scraping complete. Total listings: {len(all_listings)}")
        return all_listings
