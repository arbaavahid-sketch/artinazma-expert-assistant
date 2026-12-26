"""
لینک رسمی استانداردهای ASTM (سری D).

لینک صفحه‌ی هر استاندارد ASTM سری D به‌صورت قطعی از روی کد ساخته می‌شود:
    https://store.astm.org/standards/d<شماره>
(حروف کوچک، بدون صفرِ ابتدایی).

چرا این ماژول لازم است: مدل زبانی حتی با وب‌سرچ روشن هم URL را با الگوی غلط
بازتولید می‌کند (مثلاً www.astm.org/d0086 به‌جای store.astm.org/standards/d86).
پس لینک را به‌جای مدل، خودمان می‌سازیم. برای کدهایی که در دیکشنری داخلی نیستند،
با یک درخواست سبک بررسی می‌کنیم کد واقعی است یا نه تا لینکِ مرده به کاربر داده نشود.

نتیجه‌ی هر کد کش می‌شود؛ پس تأخیرِ بررسی فقط بار اولِ یک کدِ نو رخ می‌دهد. اگر
بررسی به هر دلیلی شکست بخورد (خطای شبکه، بلاک، تایم‌اوت)، None برمی‌گردد و
فراخوان باید لینک را با یک احتیاط نرم بدهد — نه اینکه پاسخ را بلاک کند.
"""

import json
import logging
import os
import re
import threading
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

import requests

logger = logging.getLogger("artin_scheduler")

_STORE_URL = "https://store.astm.org/standards/{code}"
_TIMEOUT = float(os.getenv("ASTM_CHECK_TIMEOUT", "6"))
_UA = "Mozilla/5.0 (compatible; ArtinBot/1.0; +https://artinazma.net)"

# code(مثل "d445") -> bool  (True=موجود، False=ناموجود). موارد نامشخص کش نمی‌شوند.
_CACHE: dict[str, bool] = {}
_LOCK = threading.Lock()


# کدهای ASTM با پیشوندِ «ASTM» — هر سری (A/B/C/D/E/F/G…). چون کدِ لختِ غیر-D
# ریسک false-positive بالایی دارد (A4، B12، C4…)، سری‌های غیر-D فقط با پیشوند ASTM
# پذیرفته می‌شوند. کدِ لختِ D (مثل «D445») برای سازگاری با رفتار قبلی حفظ می‌شود.
_PREFIXED_RE = re.compile(r"ASTM\s*[-:]?\s*([A-Za-z])\s*0*(\d{1,5})", re.IGNORECASE)
_BARE_D_RE = re.compile(r"\bD\s*0*(\d{2,5})\b", re.IGNORECASE)
_DIGITS_AND_DASHES = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩–—−", "01234567890123456789---")


def _normalize(code: str) -> str:
    """'D 445'/'d0445' → 'd445'، 'A106'/'a 106' → 'a106' (سری حفظ می‌شود)."""
    m = re.match(r"\s*([A-Za-z])\s*0*(\d+)", code)
    if not m:
        return re.sub(r"\s+", "", code).lower()
    return f"{m.group(1).lower()}{int(m.group(2))}"


def extract_astm_codes(text: str) -> list[str]:
    """
    کدهای ASTM را از متن استخراج می‌کند و به شکل «A106»/«D445» برمی‌گرداند
    (حرف بزرگ + عدد بدون صفرِ ابتدایی)، بدون تکرار و به ترتیب ظهور.
    """
    text = (text or "").translate(_DIGITS_AND_DASHES)
    codes: list[str] = []
    seen: set[str] = set()
    for series, num in _PREFIXED_RE.findall(text):
        code = f"{series.upper()}{int(num)}"
        if code not in seen:
            seen.add(code)
            codes.append(code)
    for num in _BARE_D_RE.findall(text):
        code = f"D{int(num)}"
        if code not in seen:
            seen.add(code)
            codes.append(code)
    return codes


def official_astm_url(code: str) -> str:
    """لینک رسمی صفحه‌ی استاندارد را از روی کد می‌سازد (بدون بررسی وجود)."""
    return _STORE_URL.format(code=_normalize(code))


def seed_valid(codes) -> None:
    """کدهایی که مطمئنیم واقعی‌اند (مثل دیکشنری داخلی) را از پیش معتبر علامت بزن."""
    with _LOCK:
        for c in codes:
            _CACHE[_normalize(c)] = True


def verify_astm_code(code: str):
    """
    آیا این کد یک استاندارد واقعی ASTM است؟
      True  → صفحه‌ی رسمی موجود است (HTTP 200)
      False → یافت نشد (HTTP 404)
      None  → نامشخص (خطای شبکه/بلاک/تایم‌اوت یا هر وضعیت دیگر) → لینک را با احتیاط بده
    نتیجه‌ی قطعی (True/False) کش می‌شود؛ نامشخص کش نمی‌شود تا بعداً دوباره تلاش شود.
    """
    key = _normalize(code)
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]

    result = None
    try:
        resp = requests.head(
            official_astm_url(code),
            headers={"User-Agent": _UA},
            timeout=_TIMEOUT,
            allow_redirects=True,
        )
        if resp.status_code == 200:
            result = True
        elif resp.status_code == 404:
            result = False
        else:
            logger.info("[ASTM] verify %s → HTTP %s (نامشخص)", key, resp.status_code)
    except Exception as e:  # noqa: BLE001
        logger.info("[ASTM] verify %s failed: %s (نامشخص)", key, e)

    if result is not None:
        with _LOCK:
            _CACHE[key] = result
    return result


_SOURCE_REQUEST_RE = re.compile(
    r"لینک|link|url|آدرس|دانلود|download|خرید|بخرم|تهیه|بگیرم|کجا",
    re.IGNORECASE,
)
_COPY_REQUEST_RE = re.compile(
    r"\b(?:pdf|file|copy)\b|\bneed\s+(?:the\s+)?(?:ASTM|standard)\b"
    r"|فایل|نسخه|متن\s*کامل|نیاز\s*(?:دار|داشت)|لازم\s*(?:دار|داشت)|می[‌ ]?خوام",
    re.IGNORECASE,
)
_TECHNICAL_QUESTION_RE = re.compile(
    r"چطور|چگونه|چرا|چیست|چیه|توضیح|تفاوت|مقایسه|تفسیر|روش\s+(?:آزمون|تست)"
    r"|\b(?:what|why|how|explain|compare|difference)\b",
    re.IGNORECASE,
)
_LATEST_RE = re.compile(
    r"\b(?:latest|current|newest)\b|آخرین|جدیدترین|به[‌ ]?روز|(?:نسخه|ویرایش)[ِٔ‌ی ]*\s*(?:جاری|جدید)",
    re.IGNORECASE,
)
_EDITION_RE = re.compile(
    r"(?P<year>\d{4}|\d{2})(?P<revision>[a-z]?)"
    r"(?:(?:\s*\((?P<reapproved>\d{4})\))|r(?P<short_reapproval>\d{2}))?"
    r"(?P<editorial>e\d+)?(?![\w(])",
    re.IGNORECASE,
)
_EDITION_YEAR_RE = re.compile(
    r"(?:نسخه|ویرایش|سال|edition|revision|year)[ِٔ‌ی]*\s*[:：]?\s*(\d{4})\b",
    re.IGNORECASE,
)
_APPROVED_DOWNLOADS = Path(__file__).resolve().parent / "storage" / "approved_standard_downloads.json"
_INVENTORY_DOWNLOADS = _APPROVED_DOWNLOADS.with_name("astm_inventory_downloads.json")
_APP_DOWNLOAD_LINE = re.compile(
    r"^- \[دانلود PDF استاندارد ASTM [A-Z][^\]\n]+\]"
    r"\(https://drive\.google\.com/uc\?export=download&id=[A-Za-z0-9_-]+\)$",
    re.MULTILINE,
)


def remove_standard_download_links(answer: str) -> str:
    """Keep earlier download URLs out of the model's conversation context."""
    return _APP_DOWNLOAD_LINE.sub("", answer).rstrip()


def _read_download_registry(path: Path) -> dict:
    try:
        entries = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.warning("Cannot read the approved standard downloads registry", exc_info=True)
        return {}
    return entries if isinstance(entries, dict) else {}


def _approved_downloads() -> dict:
    return _read_download_registry(_INVENTORY_DOWNLOADS) | _read_download_registry(_APPROVED_DOWNLOADS)


def _canonical_edition_suffix(edition: re.Match) -> str:
    reapproved = edition["reapproved"]
    if edition["short_reapproval"]:
        short = int(edition["short_reapproval"])
        reapproved = str(2000 + short if short < 50 else 1900 + short)
    suffix = edition["year"][-2:] + edition["revision"].lower()
    suffix += f"({reapproved})" if reapproved else ""
    return suffix + (edition["editorial"] or "").lower()


def normalize_astm_designation(value: str) -> str | None:
    """Canonical code and explicit edition for the approved-download registry."""
    designation = re.fullmatch(
        r"(?:ASTM\s+)?([A-Z])\s*(\d{1,5})\s*-\s*(.+)",
        value.strip().translate(_DIGITS_AND_DASHES),
        re.IGNORECASE | re.ASCII,
    )
    if not designation:
        return None
    edition = _EDITION_RE.fullmatch(designation[3])
    if not edition:
        return None
    return f"{designation[1].upper()}{int(designation[2])}-{_canonical_edition_suffix(edition)}"


def _approved_astm_files(code: str, request: str, entries: dict) -> list[tuple[str, str, str | None, str | None]]:
    code_pattern = rf"\b{code[0]}\s*0*{code[1:]}\b"
    requested_editions = set()
    for code_match in re.finditer(code_pattern, request, re.IGNORECASE):
        after_code = request[code_match.end():]
        hyphen = re.match(r"\s*-\s*", after_code)
        if hyphen:
            edition = _EDITION_RE.match(after_code[hyphen.end():])
            if edition is None:
                # An explicit but unrecognized edition must not select a different file.
                return []
            requested_editions.add(_canonical_edition_suffix(edition))
        else:
            year = re.match(r"\s*\((\d{4})\)|\s+(\d{4})\b", after_code)
            if year:
                requested_editions.add((year[1] or year[2])[-2:])
    requested_years = {year[-2:] for year in _EDITION_YEAR_RE.findall(request)}
    if requested_years:
        if requested_editions:
            requested_editions = {suffix for suffix in requested_editions if suffix[:2] in requested_years}
            if not requested_editions:
                return []
        else:
            requested_editions = requested_years

    links = []
    for designation, entry in sorted(entries.items()):
        if not designation.startswith(f"{code}-") or not isinstance(entry, dict):
            continue
        suffix = designation.removeprefix(f"{code}-")
        edition = _EDITION_RE.fullmatch(suffix)
        if not edition or len(edition["year"]) != 2 or (requested_editions and suffix not in requested_editions):
            continue
        file_id = entry.get("drive_file_id")
        license_reference = entry.get("license_reference")
        if not isinstance(file_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", file_id):
            continue
        checksum = None
        if entry.get("distribution") == "astm_inventory":
            checksum = entry.get("md5_checksum")
            if not isinstance(checksum, str) or not re.fullmatch(r"[a-f0-9]{32}", checksum):
                continue
        elif (
            entry.get("distribution") not in {"public_download", "customer_download"}
            or not isinstance(license_reference, str) or not license_reference.strip()
        ):
            continue
        if "expires_on" in entry:
            try:
                if date.fromisoformat(entry["expires_on"]) < date.today():
                    continue
            except (TypeError, ValueError):
                continue
        links.append((designation, file_id, entry.get("expires_on"), checksum))
    return links


def _standalone_astm_edition(message: str) -> str | None:
    designation = normalize_astm_designation(message)
    if designation and designation.partition("-")[0] in extract_astm_codes(message):
        return designation
    return None


def is_direct_astm_source_request(message: str) -> bool:
    if _standalone_astm_edition(message):
        return True
    return bool(
        extract_astm_codes(message)
        and (_SOURCE_REQUEST_RE.search(message) or _COPY_REQUEST_RE.search(message))
        and not _TECHNICAL_QUESTION_RE.search(message)
    )


def _grant_astm_download(file_id: str, email: str, expires_on: str | None, checksum: str | None) -> str:
    from standard_customer_access import grant_standard_viewer

    if grant_standard_viewer(file_id, email, expires_on, **({"expected_md5": checksum} if checksum else {})):
        return f"https://drive.google.com/uc?export=download&id={file_id}"
    return ""


def customer_astm_download(designation: str, customer_id: int) -> dict[str, str] | None:
    from standard_customer_access import verified_google_email

    code = designation.partition("-")[0]
    entries = _approved_downloads()
    files = _approved_astm_files(code, designation, {designation: entries.get(designation)})
    if not files:
        return None
    _, file_id, expires_on, checksum = files[0]
    email = verified_google_email(customer_id)
    if not email:
        return {"error": "google_account_unverified"}
    url = _grant_astm_download(file_id, email, expires_on, checksum)
    if not url:
        return {"error": "drive_access_failed"}
    return {"designation": designation, "download_url": url, "official_url": official_astm_url(code)}


def astm_link_tail(
    message: str, answer: str, previous_question: str = "", *, customer_id: int | None = None,
) -> str:
    """Append the publisher's standard page and any approved per-edition downloads."""
    request = (message or "").translate(_DIGITS_AND_DASHES)
    edition = _standalone_astm_edition(request)
    if edition:
        request = f"دانلود ASTM {edition}"
    asks_for_source = bool(_SOURCE_REQUEST_RE.search(request))
    asks_for_copy = bool(_COPY_REQUEST_RE.search(request))
    if not (asks_for_source or asks_for_copy):
        return ""

    codes = extract_astm_codes(request)
    if not codes and re.search(r"دانلودش|لینکش|فایلش|نسخه|استاندارد|\b(?:standard|it)\b", request, re.I):
        previous = previous_question.translate(_DIGITS_AND_DASHES)
        previous_codes = extract_astm_codes(previous)
        if len(previous_codes) == 1:
            codes = previous_codes
            if not _EDITION_YEAR_RE.search(request):
                request = f"{previous}\n{request}"
    if not codes:
        return ""

    answer_text = answer or ""
    entries = {} if _LATEST_RE.search(request) else _approved_downloads()
    downloads: list[str] = []
    official: list[str] = []
    approved_files = []
    for code in codes:
        approved = _approved_astm_files(code, request, entries)
        approved_files.extend(approved)
        url = official_astm_url(code)
        if url in answer_text or (not approved and verify_astm_code(code) is False):
            continue
        official.append(f"- [{code}]({url})")

    if len(approved_files) > 1 and len(codes) == 1:
        editions = [f"`{designation}`" for designation, *_ in approved_files]
        downloads.append(
            "ویرایش‌های موجود برای دانلود: " + "، ".join(editions)
            + f"\n\nویرایش موردنظرت را مشخص کن. مثلاً «لینک دانلود ASTM {approved_files[-1][0]}»."
        )
    elif approved_files and len(codes) != 1:
        downloads.append("برای دریافت PDF، کد و ویرایش یک استاندارد را مشخص کنید.")
    elif approved_files:
        from standard_customer_access import verified_google_email

        designation, file_id, expires_on, checksum = approved_files[0]
        if not customer_id:
            downloads.append("برای دریافت PDF، [وارد حساب آرتین شوید](/customer-login).")
        else:
            email = verified_google_email(customer_id)
            if not email:
                query = urlencode({"edition": designation})
                downloads.append(f"برای دریافت PDF، [حساب گوگل خود را تأیید کنید](/standard-download-account?{query}).")
            elif url := _grant_astm_download(file_id, email, expires_on, checksum):
                if url not in answer_text:
                    downloads.append(f"- [دانلود PDF استاندارد ASTM {designation}]({url})")
            else:
                downloads.append("دسترسی گوگل‌درایو به این PDF برقرار نشد.")

    sections = []
    if downloads:
        sections.append("\n".join(downloads))
    if official:
        sections.append("صفحهٔ رسمی خرید و مشاهده در ASTM\n" + "\n".join(official))
    return "\n\n" + "\n\n".join(sections) if sections else ""


def build_official_links(codes: list[str], known_codes: set[str]) -> str:
    """
    یک بلوک متن برای تزریق به context می‌سازد که لینک رسمی هر کد را می‌دهد و به
    مدل دستور می‌دهد فقط همین‌ها را بدهد. کدهای دیکشنری بدون بررسی معتبرند؛ بقیه
    با verify بررسی می‌شوند.
    """
    lines: list[str] = []
    for code in codes:
        url = official_astm_url(code)
        if code in known_codes:
            lines.append(f"• {code}: {url}")
            continue
        status = verify_astm_code(code)
        if status is True:
            lines.append(f"• {code}: {url}")
        elif status is False:
            lines.append(
                f"• {code}: این کد استاندارد معتبر ASTM یافت نشد؛ لینک نده و به کاربر بگو کد را بررسی کند."
            )
        else:
            lines.append(
                f"• {code}: {url} (اگر باز نشد، کد را در store.astm.org جستجو کنید)"
            )
    if not lines:
        return ""
    return (
        "لینک رسمی استاندارد(ها) — هنگام پاسخ مستقیم، کوتاه و با اطمینان فقط همین لینک(ها) را بده و "
        "هرگز URL دیگری از خودت نساز یا حدس نزن. هرگز ننویس که استاندارد «حق نشر/کپی‌رایت» دارد یا "
        "«نمی‌توانی لینک بدهی»، و هرگز کاربر را به «جست‌وجو در astm.org»، «site:astm.org» یا «به سایت "
        "ASTM برو و سرچ کن» ارجاع نده — لینک را داری، فقط همان را بده:\n" + "\n".join(lines)
    )
