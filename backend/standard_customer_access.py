import hmac
import logging
import os
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import google_auth_httplib2
import httplib2
import requests
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token, service_account
from googleapiclient.discovery import build

from repositories.customer_repo import get_customer_by_id
from repositories.settings_repo import get_setting, set_setting

logger = logging.getLogger("artin_scheduler")


def google_account_configuration() -> tuple[str, str, str]:
    client_id, secret, redirect_uri = (os.getenv(name, "").strip() for name in (
        "STANDARD_GOOGLE_CLIENT_ID", "STANDARD_GOOGLE_CLIENT_SECRET", "STANDARD_GOOGLE_REDIRECT_URI",
    ))
    return client_id, secret, redirect_uri


def _approved_customer_email(customer_id: int) -> str:
    customer = get_customer_by_id(customer_id)
    if not customer or customer.get("is_blocked") or customer.get("approval_status") != "approved":
        return ""
    return (customer.get("email") or "").strip().lower()


def verify_google_account(customer_id: int, code: str, nonce: str) -> bool:
    client_id, secret, redirect_uri = google_account_configuration()
    if not all((client_id, secret, redirect_uri)):
        return False
    response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code, "client_id": client_id, "client_secret": secret,
            "redirect_uri": redirect_uri, "grant_type": "authorization_code",
        },
        timeout=10,
    )
    response.raise_for_status()
    token = response.json().get("id_token")
    if not isinstance(token, str):
        return False
    google_request = GoogleRequest()

    def request_google_keys(*args, **kwargs):
        return google_request(*args, **(kwargs | {"timeout": 10}))

    claims = id_token.verify_oauth2_token(token, request_google_keys, client_id)
    claim_nonce = claims.get("nonce")
    email = str(claims.get("email") or "").strip().lower()
    if (
        not isinstance(claim_nonce, str) or not hmac.compare_digest(claim_nonce, nonce)
        or claims.get("email_verified") is not True
        or not (email.endswith("@gmail.com") or claims.get("hd"))
        or not email or email != _approved_customer_email(customer_id)
    ):
        return False
    set_setting(f"standard_google_email:{customer_id}", email)
    return True


def verified_google_email(customer_id: int) -> str:
    email = _approved_customer_email(customer_id)
    if email and get_setting(f"standard_google_email:{customer_id}") == email:
        return email
    return ""


def _sharing_drive():
    credential_file = os.environ["STANDARD_DRIVE_SHARING_ACCOUNT_FILE"].strip()
    if not Path(credential_file).is_absolute():
        credential_file = str(Path(__file__).resolve().parent / credential_file)
    credentials = service_account.Credentials.from_service_account_file(
        credential_file, scopes=["https://www.googleapis.com/auth/drive"],
    )
    http = google_auth_httplib2.AuthorizedHttp(credentials, http=httplib2.Http(timeout=10))
    return build("drive", "v3", http=http, cache_discovery=False)


def grant_standard_viewer(
    file_id: str, email: str, expires_on: str | None, *, expected_md5: str | None = None,
) -> bool:
    """Grant a named Viewer on a registered, private PDF. Never share a folder."""
    from standard_download_import import _registry_lock

    if not os.getenv("STANDARD_DRIVE_SHARING_ACCOUNT_FILE", "").strip():
        return False
    try:
        # Drive does not support concurrent permission changes on the same item.
        import astm_link_service

        lock_dir = astm_link_service._APPROVED_DOWNLOADS.parent / "standard_sharing"
        lock_dir.mkdir(parents=True, exist_ok=True)
        with _registry_lock(lock_dir / file_id):
            drive = _sharing_drive()
            file = drive.files().get(
                fileId=file_id, fields="mimeType,trashed,copyRequiresWriterPermission,md5Checksum",
                supportsAllDrives=True,
            ).execute()
            if file.get("trashed") or file.get("copyRequiresWriterPermission") or file.get("mimeType") != "application/pdf":
                return False
            if expected_md5 and file.get("md5Checksum") != expected_md5:
                return False

            cutoff = None
            if expires_on:
                approval_end = datetime.combine(
                    date.fromisoformat(expires_on) + timedelta(days=1), time.min, timezone.utc,
                )
                now = datetime.now(timezone.utc)
                if approval_end <= now:
                    return False
                cutoff = min(approval_end, now + timedelta(days=364))

            permissions = drive.permissions()
            existing = None
            page_token = None
            while True:
                page = permissions.list(
                    fileId=file_id, pageToken=page_token, supportsAllDrives=True,
                    fields="nextPageToken,permissions(type,role,emailAddress,deleted,expirationTime)",
                ).execute()
                for permission in page.get("permissions", []):
                    if permission.get("deleted"):
                        continue
                    if permission.get("type") in {"anyone", "domain"}:
                        return False
                    if permission.get("type") == "user" and permission.get("emailAddress", "").lower() == email:
                        existing = permission
                page_token = page.get("nextPageToken")
                if not page_token:
                    break

            if existing:
                expiry = existing.get("expirationTime")
                expiry_date = datetime.fromisoformat(expiry.replace("Z", "+00:00")) if expiry else None
                # Existing Drive rights suffice. Creation below still grants only Viewer.
                return existing.get("role") in {"reader", "commenter", "writer", "fileOrganizer", "organizer", "owner"} and (
                    not cutoff or (expiry_date is not None and expiry_date <= cutoff)
                ) and (not expiry_date or expiry_date > datetime.now(timezone.utc))

            body = {"type": "user", "role": "reader", "emailAddress": email}
            if cutoff:
                body["expirationTime"] = cutoff.isoformat().replace("+00:00", "Z")
            granted = permissions.create(
                fileId=file_id, body=body, sendNotificationEmail=False,
                supportsAllDrives=True, fields="id,role,type,expirationTime",
            ).execute()
            return bool(
                granted.get("id") and granted.get("type") == "user" and granted.get("role") == "reader"
                and (not cutoff or granted.get("expirationTime"))
            )
    except Exception as exc:
        logger.warning("Standard PDF sharing failed (%s)", type(exc).__name__)
        return False
