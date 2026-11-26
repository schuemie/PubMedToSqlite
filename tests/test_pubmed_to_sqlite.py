import gzip
import hashlib
import sqlite3

import pytest

from pubmed_to_sqlite import cli, database, download
from pubmed_to_sqlite.config import Settings


def article(pmid: int, title: str) -> str:
    return f"""
    <PubmedArticle>
      <MedlineCitation>
        <PMID Version="1">{pmid}</PMID>
        <Article>
          <Journal>
            <ISSN>1234-5678</ISSN>
            <JournalIssue><Volume>1</Volume><Issue>2</Issue>
              <PubDate><Year>2020</Year><Month>Jan</Month><Day>5</Day></PubDate></JournalIssue>
            <Title>Journal</Title><ISOAbbreviation>J</ISOAbbreviation>
          </Journal>
          <ArticleTitle>{title}</ArticleTitle>
          <Abstract><AbstractText>Abstract {pmid}</AbstractText></Abstract>
          <AuthorList><Author><LastName>Doe</LastName><ForeName>Jane</ForeName></Author></AuthorList>
          <Language>eng</Language>
          <PublicationTypeList><PublicationType>Journal Article</PublicationType></PublicationTypeList>
          <Pagination><MedlinePgn>1-2</MedlinePgn></Pagination>
        </Article>
        <MedlineJournalInfo><MedlineTA>J Abbr</MedlineTA></MedlineJournalInfo>
      </MedlineCitation>
    </PubmedArticle>"""


def write_xml(path, articles=(), deletes=()):
    body = "".join(article(p, t) for p, t in articles)
    if deletes:
        body += "<DeleteCitation>" + "".join(f'<PMID Version="1">{p}</PMID>' for p in deletes) + "</DeleteCitation>"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(f"<PubmedArticleSet>{body}</PubmedArticleSet>")


def test_process_inserts_replaces_and_deletes(tmp_path):
    con = database.connect(str(tmp_path / "db.sqlite"))
    write_xml(tmp_path / "pubmed25n0001.xml.gz", [(1, "One"), (2, "Two")])
    database.process_xml_file(con, str(tmp_path / "pubmed25n0001.xml.gz"))
    assert database.get_max_file_number(con) == 1

    write_xml(tmp_path / "pubmed25n0002.xml.gz", [(1, "One updated")], deletes=[2])
    database.process_xml_file(con, str(tmp_path / "pubmed25n0002.xml.gz"))
    rows = con.execute("SELECT pmid, title, file_number FROM pubmed_articles").fetchall()
    assert rows == [(1, "One updated", 2)]
    assert database.get_max_file_number(con) == 2


def test_list_remote_files(monkeypatch):
    html = ('<a href="pubmed25n0002.xml.gz">x</a><a href="pubmed25n0002.xml.gz.md5">x</a>'
            '<a href="pubmed25n0001.xml.gz">x</a><a href="README.txt">x</a>')
    monkeypatch.setattr(download, "_fetch", lambda url: html.encode())
    assert download.list_remote_files("http://x/") == [(1, "pubmed25n0001.xml.gz"), (2, "pubmed25n0002.xml.gz")]


class FakeResponse:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, n=-1):
        chunk = self.data[self.pos:] if n < 0 else self.data[self.pos:self.pos + n]
        self.pos += len(chunk)
        return chunk


def fake_server(monkeypatch, content, md5s):
    """md5s is a list of hashes served in turn for consecutive .md5 requests."""
    md5_iter = iter(md5s)
    monkeypatch.setattr(download, "_fetch", lambda url: next(md5_iter).encode())
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda url, timeout=None: FakeResponse(content))
    monkeypatch.setattr(download.time, "sleep", lambda s: None)


def test_download_retries_after_md5_mismatch(tmp_path, monkeypatch):
    content = b"data"
    good = hashlib.md5(content).hexdigest()
    fake_server(monkeypatch, content, ["0" * 32, good])
    path = download.download_file("http://x/", "pubmed25n0001.xml.gz", str(tmp_path))
    assert open(path, "rb").read() == content
    assert not (tmp_path / "pubmed25n0001.xml.gz.part").exists()


def test_download_fails_after_retries(tmp_path, monkeypatch):
    fake_server(monkeypatch, b"data", ["0" * 32] * download.RETRIES)
    with pytest.raises(RuntimeError):
        download.download_file("http://x/", "pubmed25n0001.xml.gz", str(tmp_path))
    assert not (tmp_path / "pubmed25n0001.xml.gz").exists()


def test_create_refuses_existing_database(tmp_path):
    db = tmp_path / "db.sqlite"
    sqlite3.connect(db).close()
    with pytest.raises(SystemExit):
        cli.create(Settings(sqlite_path=str(db), xml_folder=str(tmp_path)))


def test_update_requires_database(tmp_path):
    with pytest.raises(SystemExit):
        cli.update(Settings(sqlite_path=str(tmp_path / "missing.sqlite"), xml_folder=str(tmp_path)))


def test_update_only_processes_newer_files(tmp_path, monkeypatch):
    db = str(tmp_path / "db.sqlite")
    con = database.connect(db)
    write_xml(tmp_path / "pubmed25n0005.xml.gz", [(1, "One")])
    database.process_xml_file(con, str(tmp_path / "pubmed25n0005.xml.gz"))
    con.close()

    monkeypatch.setattr(download, "list_remote_files",
                        lambda url: [(4, "pubmed25n0004.xml.gz"), (5, "pubmed25n0005.xml.gz"),
                                     (6, "pubmed25n0006.xml.gz")])
    fetched = []

    def fake_download(url, name, folder):
        fetched.append(name)
        write_xml(tmp_path / name, [(2, "Two")])
        return str(tmp_path / name)

    monkeypatch.setattr(download, "download_file", fake_download)
    cli.update(Settings(sqlite_path=db, xml_folder=str(tmp_path)))
    assert fetched == ["pubmed25n0006.xml.gz"]
    assert database.get_max_file_number(sqlite3.connect(db)) == 6
