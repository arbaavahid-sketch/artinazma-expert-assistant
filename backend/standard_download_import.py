import csv
import io
import json
import os
import re
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs, urlsplit

import astm_link_service


IMPORT_COLUMNS = ("designation", "drive_file", "license_reference", "expires_on")
MAX_CSV_LENGTH = 5_000_000
_DRIVE_ID = re.compile(r"[A-Za-z0-9_-]+")


class ImportValidationError(ValueError):
    def __init__(self, message: str, row: int | None = None):
        super().__init__(message)
        self.row = row


def _drive_file_id(value: str) -> str | None:
    if _DRIVE_ID.fullmatch(value):
        return value
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc != "drive.google.com":
        return None
    params = parse_qs(url.query)
    # The download registry only stores IDs, so URLs requiring a resource key cannot be imported.
    if "resourcekey" in params:
        return None
    match = re.fullmatch(r"/file/d/([A-Za-z0-9_-]+)(?:/(?:view|preview|edit))?/?", url.path)
    if match:
        return match[1]
    ids = params.get("id", [])
    if url.path in {"/open", "/uc"} and len(ids) == 1 and _DRIVE_ID.fullmatch(ids[0]):
        return ids[0]
    return None


def _csv_entries(document: str, shared_license: str) -> dict:
    reader = csv.reader(io.StringIO(document.removeprefix("\ufeff"), newline=""), strict=True)
    entries = {}
    drive_ids = set()
    try:
        columns = [header.strip() for header in next(reader, [])]
        inventory = {"primary_astm_code", "edition_year", "drive_id"} <= set(columns)
        if len(set(columns)) != len(columns) or not (
            inventory or {"designation", "drive_file"} <= set(columns)
        ):
            raise ImportValidationError("ستون‌های فایل با الگوی CSV یا فهرست موجودی Drive مطابقت ندارند.", 1)
        for values in reader:
            row = reader.line_num
            if not any(value.strip() for value in values):
                continue
            if len(values) != len(columns):
                raise ImportValidationError("تعداد ستون‌های این ردیف با سربرگ برابر نیست.", row)
            fields = dict(zip(columns, (value.strip() for value in values)))
            designation_text = fields.get("designation", "")
            drive_file = fields.get("drive_file", "")
            if inventory and not designation_text:
                code = fields["primary_astm_code"]
                year = fields["edition_year"]
                reapproved = fields.get("reapproval_year")
                designation_text = f"{code}-{year}{fields.get('edition_suffix', '')}"
                if reapproved:
                    designation_text += f"({reapproved})"
                designation_text += fields.get("reapproval_suffix", "")
            designation = astm_link_service.normalize_astm_designation(designation_text)
            if not designation:
                raise ImportValidationError("کد ASTM را با شمارهٔ دقیق ویرایش وارد کنید.", row)
            file_id = _drive_file_id(drive_file or fields.get("drive_id", ""))
            if not file_id:
                raise ImportValidationError("شناسه یا لینک مستقیم یک فایل Google Drive لازم است.", row)
            if designation in entries or file_id in drive_ids:
                raise ImportValidationError("ویرایش استاندارد یا شناسهٔ فایل در CSV تکرار شده است.", row)
            reference = fields.get("license_reference") or shared_license
            if not reference or len(reference) > 500:
                raise ImportValidationError("مرجع مجوز انتشار را با حداکثر ۵۰۰ نویسه وارد کنید.", row)
            entry = {
                "distribution": "customer_download",
                "drive_file_id": file_id,
                "license_reference": reference,
            }
            expiry = fields.get("expires_on")
            if expiry:
                try:
                    expiry_date = date.fromisoformat(expiry)
                except ValueError:
                    raise ImportValidationError("تاریخ انقضا را با قالب YYYY-MM-DD وارد کنید.", row) from None
                if expiry_date.isoformat() != expiry:
                    raise ImportValidationError("تاریخ انقضا را با قالب YYYY-MM-DD وارد کنید.", row)
                if expiry_date < date.today():
                    raise ImportValidationError("مهلت این مجوز گذشته است.", row)
                entry["expires_on"] = expiry
            entries[designation] = (row, entry)
            drive_ids.add(file_id)
    except csv.Error:
        raise ImportValidationError("ساختار CSV معتبر نیست.", reader.line_num) from None
    if not entries:
        raise ImportValidationError("فایل CSV هیچ ردیفی برای ثبت ندارد.")
    return entries


@contextmanager
def _registry_lock(path: Path):
    with path.with_suffix(".lock").open("a+b") as lock_file:
        if os.name == "nt":
            import msvcrt

            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        yield


def _write_registry(path: Path, entries: dict) -> None:
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp_path = Path(handle.name)
        try:
            json.dump(entries, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.close()
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


def import_standard_downloads(document: str, shared_license: str = "") -> dict[str, int]:
    incoming = _csv_entries(document, shared_license.strip())
    path = astm_link_service._APPROVED_DOWNLOADS
    path.parent.mkdir(parents=True, exist_ok=True)
    with _registry_lock(path):
        try:
            stored = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            stored = {}
        if not isinstance(stored, dict):
            raise ValueError("Invalid standard download registry")
        known_ids = {
            entry["drive_file_id"] for entry in stored.values()
            if isinstance(entry, dict) and isinstance(entry.get("drive_file_id"), str)
        }
        added = 0
        for designation, (row, entry) in incoming.items():
            if designation in stored:
                # Previously approved public distribution also covers named delivery.
                prior = stored[designation]
                if isinstance(prior, dict) and prior.get("distribution") == "public_download":
                    prior = {**prior, "distribution": "customer_download"}
                if prior != entry:
                    raise ImportValidationError(f"برای {designation} قبلاً ثبت متفاوتی وجود دارد.", row)
                continue
            if entry["drive_file_id"] in known_ids:
                raise ImportValidationError("این فایل قبلاً برای ویرایش دیگری ثبت شده است.", row)
            stored[designation] = entry
            added += 1
        if added:
            _write_registry(path, stored)
    return {"added": added, "unchanged": len(incoming) - added, "registered": len(stored)}
