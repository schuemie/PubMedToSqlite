import argparse
import logging
import os
import sys
from typing import List, Optional

from pubmed_to_sqlite import database, download
from pubmed_to_sqlite.config import load_settings, Settings
from pubmed_to_sqlite.logging_setup import open_log


def _download_and_process(con, folder_url: str, files, settings: Settings) -> None:
    for _, file_name in files:
        path = download.download_file(folder_url, file_name, settings.xml_folder)
        database.process_xml_file(con, path)


def create(settings: Settings) -> None:
    if os.path.exists(settings.sqlite_path):
        raise SystemExit(f"{settings.sqlite_path} already exists. Delete it manually to create a new database, "
                         f"or run the 'update' command instead.")
    con = database.connect(settings.sqlite_path)
    try:
        _download_and_process(con, download.BASELINE_URL, download.list_remote_files(download.BASELINE_URL), settings)
        _download_and_process(con, download.UPDATEFILES_URL,
                              download.list_remote_files(download.UPDATEFILES_URL), settings)
    finally:
        con.close()


def update(settings: Settings) -> None:
    if not os.path.exists(settings.sqlite_path):
        raise SystemExit(f"{settings.sqlite_path} does not exist. Run the 'create' command first.")
    con = database.connect(settings.sqlite_path)
    try:
        last = database.get_max_file_number(con)
        if last is None:
            raise SystemExit(f"{settings.sqlite_path} contains no articles. Delete it and run 'create'.")
        new_files = [f for f in download.list_remote_files(download.UPDATEFILES_URL) if f[0] > last]
        logging.info(f"Last processed file: {last}; {len(new_files)} new file(s)")
        _download_and_process(con, download.UPDATEFILES_URL, new_files, settings)
    finally:
        con.close()


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(prog="pubmed-to-sqlite", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in [("create", "Create a new database from the PubMed baseline and update files"),
                            ("update", "Add new PubMed update files to an existing database")]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("config", nargs="?", help="Optional YAML file with sqlite_path, xml_folder and log_path")
    args = parser.parse_args(argv)

    settings = load_settings(args.config)
    open_log(settings.log_path)
    {"create": create, "update": update}[args.command](settings)


if __name__ == "__main__":
    main(sys.argv[1:])
