import hashlib
import logging
import os
import re
import time
import urllib.request
from typing import List, Tuple

from pubmed_to_sqlite.parser import extract_sequence_number

BASE_URL = "https://ftp.ncbi.nlm.nih.gov/pubmed"
BASELINE_URL = f"{BASE_URL}/baseline/"
UPDATEFILES_URL = f"{BASE_URL}/updatefiles/"
RETRIES = 3
TIMEOUT = 60


def _fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
        return response.read()


def list_remote_files(folder_url: str) -> List[Tuple[int, str]]:
    """Return (file_number, file_name) for all *.xml.gz files in the folder, sorted by file number."""
    html = _fetch(folder_url).decode("utf-8", errors="replace")
    names = set(re.findall(r'href="([^"/]+\.xml\.gz)"', html))
    files = [(extract_sequence_number(name), name) for name in names]
    return sorted((number, name) for number, name in files if number is not None)


def _md5_of_file(path: str) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _expected_md5(md5_url: str) -> str:
    match = re.search(r"[0-9a-fA-F]{32}", _fetch(md5_url).decode("utf-8", errors="replace"))
    if match is None:
        raise ValueError(f"No MD5 hash found at {md5_url}")
    return match.group(0).lower()


def download_file(folder_url: str, file_name: str, target_folder: str) -> str:
    """Download a file with MD5 verification and retries. Returns the local path.

    Raises after the final failed attempt, because files must be processed in order.
    """
    os.makedirs(target_folder, exist_ok=True)
    target = os.path.join(target_folder, file_name)
    partial = target + ".part"
    url = folder_url + file_name

    for attempt in range(1, RETRIES + 1):
        try:
            expected = _expected_md5(url + ".md5")
            if os.path.exists(target) and _md5_of_file(target) == expected:
                logging.info(f"{file_name} already downloaded")
                return target
            logging.info(f"Downloading {file_name} (attempt {attempt})")
            with urllib.request.urlopen(url, timeout=TIMEOUT) as response, open(partial, "wb") as out:
                while block := response.read(1 << 20):
                    out.write(block)
            if _md5_of_file(partial) != expected:
                raise ValueError(f"MD5 mismatch for {file_name}")
            os.replace(partial, target)
            return target
        except (OSError, ValueError) as error:
            logging.warning(f"Download of {file_name} failed: {error}")
            if os.path.exists(partial):
                os.remove(partial)
            if attempt == RETRIES:
                raise RuntimeError(f"Could not download {file_name} after {RETRIES} attempts") from error
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")
