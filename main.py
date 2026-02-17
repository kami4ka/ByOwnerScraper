import argparse
import logging
import os
import sys

from config import DEFAULT_OUTPUT_PATH
from models import ListingCollection
from scraper import ByOwnerScraper


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scrape rental listings from ByOwner.com via ScrapingAnt"
    )
    parser.add_argument(
        "--state",
        required=True,
        help="State slug (e.g. 'new-york', 'california')",
    )
    parser.add_argument(
        "--city",
        required=True,
        help="City slug (e.g. 'newburgh', 'los-angeles')",
    )
    parser.add_argument(
        "--bounds",
        nargs=4,
        type=float,
        required=True,
        metavar=("MIN_LAT", "MAX_LAT", "MIN_LON", "MAX_LON"),
        help="Geographic bounds: min_lat max_lat min_lon max_lon",
    )
    parser.add_argument(
        "--property-types",
        nargs="+",
        default=None,
        help="Property types (e.g. homes condo townhouse)",
    )
    parser.add_argument(
        "--page", type=int, default=1, help="Starting page number (default: 1)"
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="Max pages to fetch. 0 = all pages (default: 0)",
    )
    parser.add_argument(
        "--min-price", type=int, default=None, help="Minimum price filter"
    )
    parser.add_argument(
        "--max-price", type=int, default=None, help="Maximum price filter"
    )
    parser.add_argument(
        "--min-bedrooms", type=int, default=None, help="Minimum bedrooms filter"
    )
    parser.add_argument(
        "--max-bedrooms", type=int, default=None, help="Maximum bedrooms filter"
    )
    parser.add_argument(
        "--min-bathrooms", type=int, default=None, help="Minimum bathrooms filter"
    )
    parser.add_argument(
        "--max-bathrooms", type=int, default=None, help="Maximum bathrooms filter"
    )
    parser.add_argument(
        "--min-sqft", type=int, default=None, help="Minimum square footage"
    )
    parser.add_argument(
        "--max-sqft", type=int, default=None, help="Maximum square footage"
    )
    parser.add_argument(
        "--output", "-o", default=DEFAULT_OUTPUT_PATH, help="Output CSV file path"
    )
    parser.add_argument(
        "--json", action="store_true", help="Also export as JSON"
    )
    parser.add_argument(
        "--api-key", help="ScrapingAnt API key (or set SCRAPINGANT_API_KEY env var)"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable verbose logging"
    )
    args = parser.parse_args()

    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)

    api_key = args.api_key or os.environ.get("SCRAPINGANT_API_KEY", "")
    if not api_key:
        logger.error(
            "ScrapingAnt API key required. Set SCRAPINGANT_API_KEY env var or use --api-key."
        )
        return 1

    # Build optional filters
    filters = {}
    for key in [
        "min_price", "max_price",
        "min_bedrooms", "max_bedrooms",
        "min_bathrooms", "max_bathrooms",
        "min_sqft", "max_sqft",
    ]:
        value = getattr(args, key)
        if value is not None:
            filters[key] = value

    min_lat, max_lat, min_lon, max_lon = args.bounds

    try:
        scraper = ByOwnerScraper(api_key=api_key)
        listings = scraper.scrape(
            state=args.state,
            city=args.city,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lon=min_lon,
            max_lon=max_lon,
            property_types=args.property_types,
            page=args.page,
            max_pages=args.max_pages,
            **filters,
        )

        if not listings:
            logger.warning("No listings found.")
            return 1

        collection = ListingCollection()
        added = collection.add_many(listings)
        logger.info(f"Collected {added} unique listings ({len(listings)} total)")

        # Ensure output directory exists
        output_dir = os.path.dirname(args.output)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)

        collection.to_csv(args.output)
        logger.info(f"Saved {len(collection)} listings to {args.output}")

        if args.json:
            json_path = args.output.rsplit(".", 1)[0] + ".json"
            collection.to_json(json_path)
            logger.info(f"Saved JSON to {json_path}")

        return 0

    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        return 1
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        return 0


if __name__ == "__main__":
    sys.exit(main())
