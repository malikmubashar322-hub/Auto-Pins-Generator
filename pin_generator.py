"""
Pinterest Pin Generator
------------------------
Reads a Google Sheet (published as CSV). Two modes, auto-detected from
your sheet's columns:

  MODE A - article link only (recommended for you):
    column: article_url
    The script visits each article page and automatically pulls out its
    headline and main photo (the same ones the site shows when you share
    it on Facebook/Twitter - called "Open Graph" tags).

  MODE B - you already have the image + title yourself:
    columns: image_url, title

For each row, builds a pin (2:3 ratio, Pinterest's preferred size):
    [ image ]
    [ random-colored gradient band with wrapped title,
      text auto-switches black/white for readability ]
    [ same image again ]
    [ small "Mubashar" watermark badge, bottom-right corner ]
and saves it as a compressed JPEG in the output folder (small file size,
no visible quality loss - see JPEG_QUALITY below).

If GOOGLE_SERVICE_ACCOUNT_JSON and SHEET_ID are set, it also writes each
pin's public GitHub link back into a "Pin Link" column in your live
Google Sheet (this part is optional - the script works fine without it,
it just skips this step).

It also always saves "pinterest_bulk_upload.csv" next to the pins -
formatted exactly for Pinterest's bulk-upload tool (Title, Media URL,
Pinterest board, Thumbnail, Description, Link, Publish date, Keywords).

Two things are asked before it starts (typed prompt if you run this
locally with `python pin_generator.py`; shown as fillable fields on
GitHub's "Run workflow" button if run through Actions):
  - how many pins per day (controls the Publish date grouping)
  - what UTM parameters to append to each article link

If there are more than CSV_CHUNK_SIZE rows (default 100), the CSV is
split into multiple files (pinterest_bulk_upload_part1.csv, _part2.csv,
...) - each one's publish dates restart fresh from "tomorrow" again,
rather than continuing on from the previous file.

Usage:
    python pin_generator.py

Config is controlled via environment variables (set as GitHub Actions
secrets/vars or workflow inputs, or just export them locally). Leave
PINS_PER_DAY / UTM_QUERY unset to be prompted for them instead:
    SHEET_CSV_URL             - required. The published CSV link from your Google Sheet.
    OUTPUT_DIR                - optional. Defaults to "pins".
    ARTICLE_COL               - optional. Defaults to "article_url".
    IMAGE_COL                 - optional. Defaults to "image_url".
    TITLE_COL                 - optional. Defaults to "title".
    WATERMARK_TEXT            - optional. Defaults to "Mubashar".
    JPEG_QUALITY              - optional. 1-95. Defaults to 85 (high quality, small file).
    PINTEREST_BOARD           - optional. Defaults to "Boredpanda Viral".
    PINTEREST_THUMBNAIL       - optional. Defaults to "0:00" (matches Pinterest's template).
    PINS_PER_DAY              - optional. If unset, you'll be prompted (default if not interactive: 10).
    UTM_QUERY                 - optional. If unset, you'll be prompted. Set to an empty
                                value to add no UTM parameters at all.
                                Default: "utm_source=pinterest&utm_medium=link&utm_campaign=folklore"
    PUBLISH_START_OFFSET_DAYS - optional. Defaults to 1 (schedule starts tomorrow).
    CSV_CHUNK_SIZE            - optional. Defaults to 100 (max rows per CSV file before splitting).
    GOOGLE_SERVICE_ACCOUNT_JSON - optional, advanced. The full contents of your service
                                account's JSON key file, pasted as one secret. Only
                                needed if you want links written directly into your
                                live Sheet instead of just using the CSV.
    SHEET_ID                  - optional, advanced. Required together with
                                GOOGLE_SERVICE_ACCOUNT_JSON to write links back.
    PIN_LINK_COL              - optional. Defaults to "Pin Link".
"""

import csv
import json
import os
import random
import re
import shutil
import sys
import unicodedata
from datetime import date, timedelta
from io import BytesIO
from typing import Tuple
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SHEET_CSV_URL = os.environ.get("SHEET_CSV_URL", "").strip()
