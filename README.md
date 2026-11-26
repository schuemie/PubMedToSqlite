PubMedToSqlite
==============

Downloads the PubMed XML files from NLM ([baseline](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/) and [updatefiles](https://ftp.ncbi.nlm.nih.gov/pubmed/updatefiles/)), parses them, and stores them in a SQLite database.

# Installation

Requires Python 3.10 or later.

```console
python -m venv .venv
source .venv/bin/activate
pip install .
```

# Usage

1. **Create a new database** (do this at the start of each year, when NLM publishes a new baseline):

   ```console
   pubmed-to-sqlite create [config.yaml]
   ```

   Downloads and processes all baseline files, followed by all update files. This refuses to run if the SQLite file already exists; delete it manually first.

2. **Update the database** (run this incrementally through the year):

   ```console
   pubmed-to-sqlite update [config.yaml]
   ```

   Downloads and processes only update files that are newer than the newest file already in the database.

# Configuration

The YAML file is optional. See `config.example.yaml`. All keys are optional, with these defaults:

| Key | Default | Description |
|---|---|---|
| `sqlite_path` | `pubmed.sqlite` | The SQLite database |
| `xml_folder` | `xml` | Where downloaded `.xml.gz` files are stored (kept after processing) |
| `log_path` | `pubmed_to_sqlite.log` | Log file |

Downloads are verified against NLM's MD5 files and retried 3 times. If a download still fails, the run aborts. For `update`, simply run it again. For `create`, delete the partial database first (downloaded files are reused).

# Database

Table `pubmed_articles`, with these principles:

1. Only one record per article. Multiple items (for example co-authors) are combined into a single string.
2. Only information useful for RAG is included:
   - for embedding: title, abstract, MeSH terms, keywords, and chemicals
   - for literature references: authors, journal, volume, issue, pagination, year

`file_number` holds the number of the XML file that last wrote the article.

**Important**: XML files must be processed in order for the database to be valid. `update` relies on this by using the highest `file_number` in the database as its starting point.

# Development

```console
pip install -e '.[test]'
pytest
```
