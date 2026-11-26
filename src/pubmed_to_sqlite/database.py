import logging
import sqlite3
from typing import Optional

from pubmed_to_sqlite.parser import parse_pubmed_xml, extract_sequence_number

COLUMNS = ["pmid", "title", "abstract", "publication_date", "mesh_terms", "keywords", "chemicals", "authors",
           "affiliations", "journal_name", "journal_abbr", "journal_medline_abbr", "issn", "issn_linking", "year",
           "volume", "issue", "pagination", "publication_types", "language", "file_number"]

CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS pubmed_articles (
        pmid INTEGER PRIMARY KEY,
        title TEXT,
        abstract TEXT,
        publication_date INTEGER,
        mesh_terms TEXT,
        keywords TEXT,
        chemicals TEXT,
        authors TEXT,
        affiliations TEXT,
        journal_name TEXT,
        journal_abbr TEXT,
        journal_medline_abbr TEXT,
        issn TEXT,
        issn_linking TEXT,
        year INTEGER,
        volume TEXT,
        issue TEXT,
        pagination TEXT,
        publication_types TEXT,
        language TEXT,
        file_number INTEGER
    )
"""


def connect(sqlite_path: str) -> sqlite3.Connection:
    con = sqlite3.connect(sqlite_path)
    con.execute(CREATE_TABLE)
    return con


def get_max_file_number(con: sqlite3.Connection) -> Optional[int]:
    return con.execute("SELECT MAX(file_number) FROM pubmed_articles").fetchone()[0]


def process_xml_file(con: sqlite3.Connection, file_path: str) -> None:
    """Parse one XML file and apply its inserts/replacements and deletions in a single transaction."""
    file_name = file_path.replace("\\", "/").rsplit("/", 1)[-1]
    file_number = extract_sequence_number(file_name)
    if file_number is None:
        raise ValueError(f"Cannot determine file number from {file_name}")

    logging.info(f"Processing {file_name}")
    logging.info("- Parsing XML")
    records = parse_pubmed_xml(file_path)

    logging.info(f"- Inserting {len(records.pmids)} records into database")
    rows = list(zip(records.pmids,
                    records.titles,
                    records.abstracts,
                    records.publication_dates,
                    records.mesh_terms,
                    records.keywords,
                    records.chemicals,
                    records.authors,
                    records.affiliations,
                    records.journal_names,
                    records.journal_abbrs,
                    records.journal_medline_abbrs,
                    records.issns,
                    records.issn_linkings,
                    records.years,
                    records.volumes,
                    records.issues,
                    records.paginations,
                    records.publication_types,
                    records.languages,
                    [file_number] * len(records.pmids)))
    placeholders = ", ".join(["?"] * len(COLUMNS))
    with con:
        con.executemany(f"INSERT OR REPLACE INTO pubmed_articles ({', '.join(COLUMNS)}) VALUES ({placeholders})",
                        rows)
        if records.delete_pmids:
            logging.info(f"- Deleting {len(records.delete_pmids)} records")
            # Chunked to stay below SQLite's bound-variable limit
            for i in range(0, len(records.delete_pmids), 500):
                chunk = records.delete_pmids[i:i + 500]
                con.execute(f"DELETE FROM pubmed_articles WHERE pmid IN ({', '.join(['?'] * len(chunk))})", chunk)
