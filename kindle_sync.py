#!/usr/bin/env python3
"""
Kindle to Simplenote Sync
Parses Kindle clippings and syncs highlights/notes to Simplenote.
"""

import os
import re
import sys
import time
import logging
import json
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional

import simplenote
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(Path(__file__).parent / "kindle_sync.log"),
    ],
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv(Path(__file__).parent / ".env")

# Get username from environment (defaults to USER env var, can be overridden with KINDLE_USER)
KINDLE_USER = (
    os.getenv("KINDLE_USER") or os.getenv("USER") or os.getenv("USERNAME") or "user"
)

# Kindle clippings file path
KINDLE_MOUNT_PATHS = [
    f"/media/{KINDLE_USER}/Kindle",
    f"/run/media/{KINDLE_USER}/Kindle",
    "/mnt/kindle",
]
CLIPPINGS_FILE = "documents/My Clippings.txt"

# Simplenote credentials
SIMPLENOTE_USER = os.getenv("SIMPLENOTE_USER")
SIMPLENOTE_PASSWORD = os.getenv("SIMPLENOTE_PASSWORD")

# Tag for synced notes
KINDLE_TAG = "kindle-highlights"
CACHE_FILE = Path(__file__).parent / ".sync_cache.json"


def load_cache() -> dict:
    """Load the sync cache from disk."""
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")
    return {}


def save_cache(cache: dict) -> None:
    """Save the sync cache to disk."""
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump(cache, f, indent=2)
    except Exception as e:
        logger.warning(f"Failed to save cache: {e}")


@dataclass
class Clipping:
    """Represents a single highlight or note from Kindle."""

    book_title: str
    author: str
    clipping_type: str  # 'Highlight' or 'Note'
    page: Optional[str] = None
    location: Optional[str] = None
    date_added: Optional[str] = None
    content: str = ""

    def format(self) -> str:
        """Format the clipping for display."""
        header_parts = []
        if self.clipping_type:
            header_parts.append(f"**{self.clipping_type}**")
        if self.page:
            header_parts.append(f"Page {self.page}")
        if self.location:
            header_parts.append(f"Location {self.location}")
        if self.date_added:
            header_parts.append(f"Added: {self.date_added}")

        header = " | ".join(header_parts)

        return f"{header}\n\n{self.content}\n"


@dataclass
class Book:
    """Represents a book with its clippings."""

    title: str
    author: str
    clippings: list = field(default_factory=list)

    def format_note(self) -> str:
        """Format all clippings as a Simplenote note."""
        lines = [
            f"# {self.title}",
            f"*by {self.author}*" if self.author else "",
            "",
            "---",
            f"*Synced from Kindle on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}*",
            f"*Total clippings: {len(self.clippings)}*",
            "",
            "---",
            "",
        ]

        # Sort clippings by location/page for better reading order
        sorted_clippings = sorted(self.clippings, key=lambda c: self._sort_key(c))

        for i, clipping in enumerate(sorted_clippings, 1):
            lines.append(f"### {i}. {clipping.clipping_type}")
            lines.append(clipping.format())
            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def _sort_key(self, clipping: Clipping) -> tuple:
        """Create a sort key from page/location."""
        page = 0
        loc = 0
        if clipping.page:
            try:
                page = int(clipping.page.split("-")[0])
            except (ValueError, IndexError):
                pass
        if clipping.location:
            try:
                loc = int(clipping.location.split("-")[0])
            except (ValueError, IndexError):
                pass
        return (page, loc)


def find_kindle_path() -> Optional[Path]:
    """Find the mounted Kindle device."""
    for mount_path in KINDLE_MOUNT_PATHS:
        clippings_path = Path(mount_path) / CLIPPINGS_FILE
        if clippings_path.exists():
            logger.info(f"Found Kindle at: {mount_path}")
            return clippings_path
    return None


def parse_clippings(clippings_path: Path) -> dict[str, Book]:
    """Parse the My Clippings.txt file and return books with their clippings."""

    with open(clippings_path, "r", encoding="utf-8-sig") as f:
        content = f.read()

    # Split by the separator
    raw_clippings = content.split("==========")

    books: dict[str, Book] = {}

    # Pattern to extract book info and metadata
    # Example: "Book Title (Author Name)"
    title_pattern = re.compile(r"^(.+?)\s*\(([^)]+)\)\s*$")

    # Pattern to extract clipping metadata
    # Example: "- Your Highlight on page 149 | Location 2282-2287 | Added on Saturday, December 27, 2025 12:10:37 PM"
    meta_pattern = re.compile(
        r"-\s*Your\s+(Highlight|Note|Bookmark)\s+"
        r"(?:on\s+page\s+(\d+(?:-\d+)?)\s*\|?\s*)?"
        r"(?:Location\s+(\d+(?:-\d+)?)\s*\|?\s*)?"
        r"(?:Added\s+on\s+(.+))?",
        re.IGNORECASE,
    )

    for raw in raw_clippings:
        lines = [line.strip() for line in raw.strip().split("\n") if line.strip()]

        if len(lines) < 2:
            continue

        # First line is book title (with author)
        title_line = lines[0]
        title_match = title_pattern.match(title_line)

        if title_match:
            book_title = title_match.group(1).strip()
            author = title_match.group(2).strip()
        else:
            book_title = title_line.strip()
            author = "Unknown"

        # Second line is metadata
        meta_line = lines[1] if len(lines) > 1 else ""
        meta_match = meta_pattern.search(meta_line)

        clipping_type = "Highlight"
        page = None
        location = None
        date_added = None

        if meta_match:
            clipping_type = meta_match.group(1) or "Highlight"
            page = meta_match.group(2)
            location = meta_match.group(3)
            date_added = meta_match.group(4)

        # Content is everything after the metadata line
        content = "\n".join(lines[2:]) if len(lines) > 2 else ""

        # Skip bookmarks without content
        if clipping_type.lower() == "bookmark" and not content:
            continue

        # Create or update book
        book_key = f"{book_title}|{author}"
        if book_key not in books:
            books[book_key] = Book(title=book_title, author=author)

        clipping = Clipping(
            book_title=book_title,
            author=author,
            clipping_type=clipping_type.capitalize(),
            page=page,
            location=location,
            date_added=date_added,
            content=content,
        )

        books[book_key].clippings.append(clipping)

    return books


def normalize_title(title: str) -> str:
    """Normalize title for comparison (case-insensitive, whitespace handling)."""
    if not title:
        return ""
    # Remove markdown heading prefix if present
    if title.startswith("# "):
        title = title[2:]
    # Strip whitespace and convert to lowercase
    title = title.strip().lower()
    # Collapse multiple spaces to single space
    title = " ".join(title.split())
    return title


def extract_note_title(note_content: str) -> Optional[str]:
    """Extract and normalize the title from note content."""
    if not note_content:
        return None
    first_line = note_content.split("\n")[0].strip()
    return normalize_title(first_line)


def is_kindle_note(note: dict) -> bool:
    """Check if a note appears to be a Kindle note based on content markers."""
    content = note.get("content", "")
    if not content:
        return False

    # Check for Kindle sync markers
    kindle_markers = [
        "Synced from Kindle",
        "*by ",  # Author line pattern
        "### ",  # Clipping headers
        "**Highlight**",
        "**Note**",
        "Location ",
        "Page ",
    ]

    # If it has the tag, definitely a Kindle note
    tags = note.get("tags", [])
    if KINDLE_TAG in tags:
        return True

    # Check content for markers (need at least 2 to be confident)
    marker_count = sum(1 for marker in kindle_markers if marker in content)
    return marker_count >= 2


def score_kindle_note(note: dict, book: Book) -> int:
    """Score how likely this note is the correct match for the book."""
    score = 0
    tags = note.get("tags", [])
    content = note.get("content", "")

    # Tag bonus (highest priority)
    if KINDLE_TAG in tags:
        score += 10

    # Content markers
    if "Synced from Kindle" in content:
        score += 5

    # Author match (case-insensitive)
    author_lower = book.author.lower()
    if f"*by {book.author}*" in content or f"*by {author_lower}*" in content:
        score += 5

    # Title match in content (beyond just first line)
    title_lower = book.title.lower()
    if title_lower in content.lower():
        score += 2

    # Modification date bonus (if available, prefer more recent)
    # Note: Simplenote API may not always provide modification date
    # This is a placeholder for future enhancement
    mod_date = note.get("modifydate") or note.get("modifyDate")
    if mod_date:
        try:
            # More recent = slightly higher score
            # This is a simple heuristic
            score += 1
        except (ValueError, TypeError):
            pass

    return score


def fetch_note_content(sn: simplenote.Simplenote, note: dict) -> Optional[dict]:
    """Fetch full note content if missing."""
    if "content" in note and note["content"]:
        return note

    note_id = note.get("key")
    if not note_id:
        logger.warning("Note missing both content and key, skipping")
        return None

    logger.debug(f"Fetching full content for note: {note_id}")
    full_note, status = sn.get_note(note_id)

    if status == 0:
        return full_note
    else:
        logger.warning(f"Failed to fetch note {note_id}: {full_note}")
        return None


def sync_to_simplenote(books: dict[str, Book]) -> None:
    """Sync books to Simplenote."""

    if not SIMPLENOTE_USER or not SIMPLENOTE_PASSWORD:
        logger.error(
            "Simplenote credentials not configured. Set SIMPLENOTE_USER and SIMPLENOTE_PASSWORD in .env"
        )
        sys.exit(1)

    # Load cache
    cache = load_cache()

    # Filter books that actually need syncing
    books_to_sync = {}
    for key, book in books.items():
        current_count = len(book.clippings)
        if current_count == 0:
            continue

        cached_count = cache.get(key, 0)
        if current_count > cached_count:
            books_to_sync[key] = book
        else:
            logger.debug(f"Skipping {book.title} - no new clippings")

    if not books_to_sync:
        logger.info("All books are up to date. Nothing to sync.")
        return

    logger.info(f"Syncing {len(books_to_sync)} books with new clippings...")

    logger.info("Connecting to Simplenote...")
    sn = simplenote.Simplenote(SIMPLENOTE_USER, SIMPLENOTE_PASSWORD)

    # Fetch all notes to catch untagged Kindle notes
    # (Still needed for title-matching, but we only do this once)
    logger.info("Fetching all notes for duplicate detection...")
    all_notes, status = sn.get_note_list(data=True)

    if status != 0:
        logger.error(f"Failed to fetch notes: {all_notes}")
        sys.exit(1)

    logger.info(f"Found {len(all_notes)} total notes")

    # Filter and process notes: fetch content, identify Kindle notes
    kindle_notes = []
    for note in all_notes:
        tags = note.get("tags", [])
        has_kindle_tag = KINDLE_TAG in tags

        full_note = fetch_note_content(sn, note)
        if not full_note:
            continue

        if has_kindle_tag or is_kindle_note(full_note):
            kindle_notes.append(full_note)

    # Build a map of existing notes by normalized title
    existing_map: dict[str, list[dict]] = {}
    for note in kindle_notes:
        title = extract_note_title(note.get("content", ""))
        if title:
            if title not in existing_map:
                existing_map[title] = []
            existing_map[title].append(note)

    # Track sync statistics
    stats = {"updated": 0, "created": 0, "errors": 0}

    # Sync each book
    for book_key, book in books_to_sync.items():
        logger.info(f"Syncing: {book.title} ({len(book.clippings)} clippings)")

        note_content = book.format_note()
        normalized_title = normalize_title(book.title)

        matching_notes = existing_map.get(normalized_title, [])

        if matching_notes:
            scored_notes = [
                (score_kindle_note(note, book), note) for note in matching_notes
            ]
            scored_notes.sort(key=lambda x: x[0], reverse=True)

            best_match = scored_notes[0][1]
            best_match["content"] = note_content
            best_match["tags"] = [KINDLE_TAG]

            result, status = sn.update_note(best_match)
            if status == 0:
                logger.info(f"  ✓ Updated: {book.title}")
                stats["updated"] += 1
                cache[book_key] = len(book.clippings)  # Update cache
            else:
                logger.error(f"  ✗ Failed to update: {book.title} - {result}")
                stats["errors"] += 1
        else:
            new_note = {"content": note_content, "tags": [KINDLE_TAG]}
            result, status = sn.add_note(new_note)
            if status == 0:
                logger.info(f"  ✓ Created: {book.title}")
                stats["created"] += 1
                cache[book_key] = len(book.clippings)  # Update cache
            else:
                logger.error(f"  ✗ Failed to create: {book.title} - {result}")
                stats["errors"] += 1

        # Small delay to avoid rate limiting
        time.sleep(0.5)

    # Save cache at the end
    save_cache(cache)

    # Summary
    logger.info("=" * 50)
    logger.info("Sync Summary:")
    logger.info(f"  Updated: {stats['updated']} notes")
    logger.info(f"  Created: {stats['created']} notes")
    if stats["errors"] > 0:
        logger.warning(f"  Errors: {stats['errors']} notes")
    logger.info("=" * 50)


def main():
    """Main entry point."""
    logger.info("=" * 50)
    logger.info("Kindle to Simplenote Sync")
    logger.info("=" * 50)

    # Find Kindle
    clippings_path = find_kindle_path()

    if not clippings_path:
        logger.error("Kindle not found. Please plug in your Kindle.")
        logger.info(f"Searched paths: {KINDLE_MOUNT_PATHS}")
        sys.exit(1)

    logger.info(f"Reading clippings from: {clippings_path}")

    # Parse clippings
    books = parse_clippings(clippings_path)

    if not books:
        logger.info("No clippings found.")
        return

    logger.info(f"Found {len(books)} books with clippings:")
    for book in books.values():
        logger.info(f"  - {book.title}: {len(book.clippings)} clippings")

    # Sync to Simplenote
    sync_to_simplenote(books)


if __name__ == "__main__":
    main()
