"""Provision file-level access for the private ASTM download inventory.

Run as a one-time operator action. The credential used for knowledge sync
remains read-only in the application.
"""

import argparse
import json
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from threading import local

import google_auth_httplib2
import httplib2
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from google_drive_service import get_drive_credentials
from standard_download_import import _write_registry


def provision(input_path: Path, output_path: Path, folder_id: str, sharing_email: str):
    entries = json.loads(input_path.read_text(encoding="utf-8"))
    candidates = {entry["drive_file_id"]: key for key, entry in entries.items()}
    credentials = get_drive_credentials().with_scopes(["https://www.googleapis.com/auth/drive"])

    def drive_client():
        http = google_auth_httplib2.AuthorizedHttp(credentials.with_scopes(credentials.scopes), http=httplib2.Http(timeout=45))
        return build("drive", "v3", http=http, cache_discovery=False)

    drive = drive_client()
    thread_state = local()
    stats = Counter()
    if output_path.exists():
        prior = json.loads(output_path.read_text(encoding="utf-8"))
        usable = {key: value for key, value in prior.items() if entries.get(key) == value}
    else:
        usable = {}
    pending = []

    def send_batch(file_ids):
        if not hasattr(thread_state, "drive"):
            thread_state.drive = drive_client()
        client = thread_state.drive
        results = []
        batch = client.new_batch_http_request(callback=lambda *result: results.append(result))
        for file_id in file_ids:
            batch.add(
                client.permissions().create(
                    fileId=file_id, body={"type": "user", "role": "writer", "emailAddress": sharing_email},
                    sendNotificationEmail=False, supportsAllDrives=True, fields="id,type,role",
                ),
                request_id=file_id,
            )
        batch.execute()
        return results

    def collect(futures, *, all_results=False):
        if not futures:
            return set()
        completed, outstanding = wait(futures, return_when=FIRST_COMPLETED) if not all_results else (futures, set())
        for task in completed:
            for file_id, result, error in task.result():
                if error:
                    status = error.resp.status if isinstance(error, HttpError) else "unknown"
                    stats[f"drive_error_{status}"] += 1
                elif result.get("type") == "user" and result.get("role") == "writer":
                    designation = candidates[file_id]
                    usable[designation] = entries[designation]
                    stats["added"] += 1
                else:
                    stats["unverified"] += 1
        if completed and usable:
            _write_registry(output_path, usable)
            print(json.dumps({"usable_editions": len(usable), **stats}), flush=True)
        return outstanding

    with ThreadPoolExecutor(max_workers=4) as executor:
        page_token = None
        futures = set()
        while True:
            page = drive.files().list(
                q=f"'{folder_id}' in parents and trashed = false and mimeType = 'application/pdf'",
                pageSize=1000, pageToken=page_token,
                fields=("nextPageToken,files(id,md5Checksum,copyRequiresWriterPermission,"
                        "capabilities(canShare),permissions(type,role,emailAddress,deleted))"),
            ).execute()
            for file in page.get("files", []):
                file_id = file["id"]
                designation = candidates.get(file_id)
                if not designation:
                    continue
                stats["seen"] += 1
                usable.pop(designation, None)
                permissions = [p for p in file.get("permissions", []) if not p.get("deleted")]
                if file.get("md5Checksum") != entries[designation]["md5_checksum"]:
                    stats["file_changed"] += 1
                elif any(p.get("type") in {"anyone", "domain"} for p in permissions):
                    stats["broadly_shared"] += 1
                elif file.get("copyRequiresWriterPermission"):
                    stats["viewer_download_blocked"] += 1
                elif not permissions or not file.get("capabilities", {}).get("canShare"):
                    stats["sharing_unavailable"] += 1
                else:
                    existing = next((p for p in permissions if p.get("emailAddress") == sharing_email), None)
                    if existing and existing.get("role") == "writer":
                        usable[designation] = entries[designation]
                        stats["existing"] += 1
                    elif existing:
                        stats["different_permission"] += 1
                    else:
                        pending.append(file_id)
                        if len(pending) == 50:
                            futures.add(executor.submit(send_batch, pending))
                            pending = []
                            if len(futures) >= 4:
                                futures = collect(futures)
            page_token = page.get("nextPageToken")
            if not page_token:
                break
        if pending:
            futures.add(executor.submit(send_batch, pending))
        collect(futures, all_results=True)
    if usable:
        _write_registry(output_path, usable)
    print(json.dumps({"candidate_editions": len(entries), "usable_editions": len(usable), **stats}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("folder_id")
    parser.add_argument("sharing_email")
    args = parser.parse_args()
    if not args.folder_id.replace("-", "").replace("_", "").isalnum():
        parser.error("Expected a Drive folder ID")
    provision(args.input, args.output, args.folder_id, args.sharing_email)
