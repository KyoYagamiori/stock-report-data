"""Freeze the official ordinary-share directory independently of screening."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .history import TZ, canonical_bytes, write_json
from .universe import _version_date, validate_universe

BSE_URL = "https://www.bse.cn/nqxxController/nqxxCnzq.do"
BSE_PAGE = "https://www.bse.cn/nq/listedcompany.html"
BASE = Path("output/boll")
LATEST = BASE / "latest/a_share_catalog.json"
SHSZ_SCOPE = "official_ordinary_A_share_directory_SH_SZ"
THREE_EXCHANGE_SCOPE = SHSZ_SCOPE + "_BJ"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bse_page(raw):
    text = raw.decode("utf-8-sig")
    if text.lstrip().startswith("["):
        parsed = json.loads(text)
    else:
        wrapper = re.fullmatch(r"\s*(?:null|[A-Za-z_$][\w.$]*)\((\[.*\])\);?\s*", text, re.S)
        if wrapper is None:
            raise ValueError("invalid_bse_jsonp_wrapper")
        parsed = json.loads(wrapper[1])
    if not isinstance(parsed, list) or len(parsed) != 1 or not isinstance(parsed[0], dict):
        raise ValueError("invalid_bse_page")
    return parsed[0]


def parse_bse(pages, trade_date):
    records = {}
    first = bse_page(pages[0])
    total, page_count = int(first["totalElements"]), int(first["totalPages"])
    if not 1 <= page_count <= 60 or len(pages) != page_count or total < 1:
        raise ValueError("bse_pages_incomplete")
    for i, raw in enumerate(pages):
        page = bse_page(raw)
        rows = page["content"]
        if (page["number"] != i or page["totalElements"] != total or page["totalPages"] != page_count
                or len(rows) != page["numberOfElements"] or not rows):
            raise ValueError("bse_page_count_or_order_changed")
        for row in rows:
            code, name = str(row["xxzqdm"]).strip(), str(row["xxzqjc"]).strip()
            if (not re.fullmatch(r"(?:920\d{3}|[48]\d{5})", code) or not name or code in records
                    or str(row["xxfcbj"]) != "2" or _version_date(row["xxjsrq"]) != trade_date):
                raise ValueError("bse_member_identity_date_or_duplicate")
            listed = _version_date(row.get("fxssrq"))
            if listed is not None and listed > trade_date:
                raise ValueError("bse_listing_date_is_future")
            records[code] = {"code": code, "name": name, "exchange": "BJ", "board": "bse",
                             "security_type": "A_SHARE", "listing_date": listed, "industry": row.get("xxhyzl"),
                             "isin": row.get("xxisin"), "official_suspension_flag": row.get("xxtpbz"),
                             "official_version_date": trade_date}
    if len(records) != total:
        raise ValueError("bse_unique_count_differs_from_reported_total")
    return [records[k] for k in sorted(records)]


def fetch_page(page):
    data = urlencode({"page": page, "typejb": "T", "xxfcbj[]": "2", "xxzqdm": "", "sortfield": "xxzqdm",
                      "sorttype": "asc"}).encode()
    request = Request(BSE_URL, data=data, headers={"Referer": BSE_PAGE, "User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=7) as response:
        raw = response.read(200001)
    if len(raw) > 200000:
        raise ValueError("bse_page_exceeds_payload_limit")
    return raw


def fetch_pages(fetcher=fetch_page):
    first = fetcher(0)
    count = int(bse_page(first)["totalPages"])
    if not 1 <= count <= 60:
        raise ValueError("bse_page_count_outside_limit")
    with ThreadPoolExecutor(max_workers=10) as pool:
        return [first, *pool.map(fetcher, range(1, count))]


def publish(root, membership, day, now, pages=None, *, shsz_only=False):
    if not membership.get("accepted") or membership.get("report_date") != day or day != now.date().isoformat():
        raise ValueError("same_day_official_shsz_membership_required")
    rel = membership["universe_file"]
    path = (root / rel).resolve()
    if not path.is_relative_to(root / BASE / "archive"):
        raise ValueError("shsz_catalog_reference_outside_archive")
    raw = path.read_bytes()
    if digest(raw) != membership["universe_sha256"]:
        raise ValueError("shsz_catalog_source_hash_mismatch")
    shsz = json.loads(raw)["records"]
    counts = validate_universe(shsz, membership["universe_count"])["exchange_counts"]
    scope = SHSZ_SCOPE if shsz_only else THREE_EXCHANGE_SCOPE
    pointer = root / LATEST
    if pointer.is_file():
        prior = json.loads(pointer.read_bytes())
        prior_scope = prior.get("scope", THREE_EXCHANGE_SCOPE if "BJ" in prior["exchange_counts"] else SHSZ_SCOPE)
        if (prior["market_date"] == day and prior["shsz_universe_sha256"] == digest(raw)
                and prior_scope == scope and pages is None):
            archived = (root / prior["selected_file"]).read_bytes()
            if digest(archived) == prior["sha256"]:
                return prior
    if not shsz_only and pages is None:
        pages = fetch_pages()
        now = datetime.now(TZ)
    beijing = [] if shsz_only else parse_bse(pages, day)
    if {x["code"] for x in shsz} & {x["code"] for x in beijing}:
        raise ValueError("duplicate_code_between_exchanges")
    if now.tzinfo is None or datetime.fromisoformat(membership["published_at"]) > now:
        raise ValueError("shsz_catalog_publication_time_invalid")
    version = BASE / "archive" / day / ("catalog-" + now.strftime("%H%M%S%f"))
    directory = root / version
    directory.mkdir(parents=True, exist_ok=False)
    catalog = {"schema_version": 1, "market_date": day, "published_at": now.isoformat(), "status": "complete",
               "scope": scope, "exchange_counts": counts, "duplicates": 0,
               "technical_screen_scope": "SH_SZ_only", "official_shsz": {"file": rel, "sha256": digest(raw)}}
    if not shsz_only:
        source = gzip.compress(canonical_bytes([page.decode("utf-8") for page in pages]), mtime=0)
        (directory / "bse-pages.json.gz").write_bytes(source)
        write_json(directory / "beijing.json", {"market_date": day, "records": beijing})
        counts["BJ"] = len(beijing)
        catalog["official_bse"] = {"file": (version / "beijing.json").as_posix(),
                                "sha256": digest((directory / "beijing.json").read_bytes()),
                                "source": BSE_URL, "source_page": BSE_PAGE, "pages": len(pages),
                                "raw_file": (version / "bse-pages.json.gz").as_posix(), "raw_sha256": digest(source),
                                "raw_page_sha256": [digest(page) for page in pages]}
    total = sum(counts.values())
    catalog["total"] = total
    write_json(directory / "catalog.json", catalog)
    result = {"market_date": day, "published_at": now.isoformat(), "total": total, "exchange_counts": counts,
              "status": "complete", "scope": scope, "selected_file": (version / "catalog.json").as_posix(),
              "shsz_universe_sha256": digest(raw), "sha256": digest((directory / "catalog.json").read_bytes())}
    write_json(pointer, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bse-pages", type=Path, help="Use immutable same-day official JSONP originals.")
    mode.add_argument("--shsz-only", action="store_true", help="Publish the official Shanghai and Shenzhen directory only.")
    args = parser.parse_args()
    root = Path.cwd()
    today = datetime.now(TZ).date().isoformat()
    index = json.loads((root / BASE / "latest/manifest.json").read_bytes())
    pages = [p.read_bytes() for p in sorted(args.bse_pages.glob("*.jsonp"))] if args.bse_pages else None
    print(json.dumps(publish(root, index["latest_universe"], today, datetime.now(TZ), pages,
                             shsz_only=args.shsz_only), ensure_ascii=False))
