import os

# ScrapingAnt API
SCRAPINGANT_API_URL = "https://api.scrapingant.com/v2/general"
SCRAPINGANT_API_KEY = os.environ.get("SCRAPINGANT_API_KEY", "")

# ByOwner base URL (POST endpoint)
BYOWNER_BASE_URL = "https://www.byowner.com/rental/houses-apartments-for-rent"

# ScrapingAnt request settings
PROXY_COUNTRY = "US"
BROWSER = "false"

# Request settings
DEFAULT_TIMEOUT = 120
MAX_RETRIES = 3
RETRY_DELAY = 2

# ByOwner pagination
DEFAULT_PER_PAGE = 20

# Output
DEFAULT_OUTPUT_PATH = "output/byowner_rentals.csv"

CSV_FIELDS = [
    "property_id",
    "mls_id",
    "property_type",
    "secondary_type",
    "address",
    "city",
    "state",
    "zip_code",
    "county",
    "price",
    "bedrooms",
    "bathrooms",
    "sqft",
    "lot_size",
    "year_built",
    "lat",
    "lon",
    "url",
    "image_url",
    "description",
    "status",
    "listing_office",
    "mls_source",
    "last_updated",
    "date_scraped",
]
