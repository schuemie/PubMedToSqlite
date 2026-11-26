import gzip
import datetime
import re
from dataclasses import dataclass, field
from typing import Tuple, Optional
from xml.etree import ElementTree
from xml.etree.ElementTree import Element


@dataclass
class Records:
    pmids: list = field(default_factory=list)
    titles: list = field(default_factory=list)
    abstracts: list = field(default_factory=list)
    publication_dates: list = field(default_factory=list)
    mesh_terms: list = field(default_factory=list)
    keywords: list = field(default_factory=list)
    chemicals: list = field(default_factory=list)
    authors: list = field(default_factory=list)
    affiliations: list = field(default_factory=list)
    journal_names: list = field(default_factory=list)
    journal_abbrs: list = field(default_factory=list)
    journal_medline_abbrs: list = field(default_factory=list)
    issns: list = field(default_factory=list)
    issn_linkings: list = field(default_factory=list)
    years: list = field(default_factory=list)
    volumes: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    paginations: list = field(default_factory=list)
    publication_types: list = field(default_factory=list)
    languages: list = field(default_factory=list)
    delete_pmids: list = field(default_factory=list)


def parse_pubmed_xml(file_path: str) -> Records:
    """
    Extract information about all citations described in the XML file. This is a subset of the information in PubMed,
    and collapses everything to a single value. For example, all author names are combined into a single (EOL-delimited)
    string.

    :param file_path: The path to the xml.gz file.
    :return: An object of type Records.
    """
    records = Records()

    with gzip.open(file_path, "rt", encoding="utf-8") as f:
        tree = ElementTree.parse(f)
        root = tree.getroot()

        for article in root.findall(".//PubmedArticle"):
            pmid_elem = article.find(".//PMID")
            version = pmid_elem.get("Version")
            if version != "1":
                continue

            # PMID
            pmid = int(pmid_elem.text) if pmid_elem is not None else None
            records.pmids.append(pmid)

            # Title
            title_elem = article.find(".//ArticleTitle")
            title = get_children_text(title_elem)
            records.titles.append(title)

            # Abstract
            abstract_sections = []
            for abstract_elem in article.findall(".//AbstractText"):
                label = abstract_elem.get("Label")
                text = get_children_text(abstract_elem)

                if text:
                    # If the section has a header, include it in the text:
                    if label:
                        section_text = f"{label}\n{text}"
                    else:
                        section_text = text

                    abstract_sections.append(section_text)

            abstract = "\n\n".join(abstract_sections) if abstract_sections else None
            records.abstracts.append(abstract)

            # Publication date
            pub_date = extract_publication_date(article)
            records.publication_dates.append(pub_date.toordinal())

            # MeSH terms
            mesh_terms_list = []
            for mesh_heading in article.findall(".//MeshHeading"):
                descriptor_name = mesh_heading.find("DescriptorName")
                if descriptor_name is not None:
                    mesh_terms_list.append(get_children_text(descriptor_name))
            mesh_terms_combined = "\n".join(mesh_terms_list) if mesh_terms_list else None
            records.mesh_terms.append(mesh_terms_combined)

            # Keywords
            keyword_list = []
            for keyword in article.findall(".//Keyword"):
                keyword_text = get_children_text(keyword)
                # Keywords don't use a controlled vocabulary, so could contain non-parseable garbage:
                if keyword_text is not None:
                    keyword_list.append(keyword_text)
            keywords_combined = "\n".join(keyword_list) if keyword_list else None
            records.keywords.append(keywords_combined)

            # Chemicals
            chemical_list = []
            for chemical in article.findall(".//NameOfSubstance"):
                chemical_list.append(get_children_text(chemical))
            chemicals_combined = "\n".join(chemical_list) if chemical_list else None
            records.chemicals.append(chemicals_combined)

            # Authors
            author_list = []
            for author in article.findall(".//Author"):
                author_list.append(parse_author(author))
            authors_combined = "\n".join(author_list) if author_list else None
            records.authors.append(authors_combined)

            # Author affiliations
            affiliation_list = []
            for author in article.findall(".//Author"):
                affiliation_list.append(parse_author_affiliations(author))
            affiliations_combined = "\n".join(affiliation_list) if affiliation_list else None
            records.affiliations.append(affiliations_combined)

            # Journal name
            journal = article.find(".//Journal")
            journal_name_elem = journal.find(".//Title")
            journal_name = get_children_text(journal_name_elem)
            records.journal_names.append(journal_name)

            # Journal abbreviation
            journal_abbr_elem = journal.find(".//ISOAbbreviation")
            journal_abbr = get_children_text(journal_abbr_elem)
            records.journal_abbrs.append(journal_abbr)

            # Journal Medline abbreviation
            journal_medline_abbr_elem = article.find(".//MedlineTA")
            journal_medline_abbr = get_children_text(journal_medline_abbr_elem)
            records.journal_medline_abbrs.append(journal_medline_abbr)

            # ISSN
            issn_elem = article.find(".//ISSN")
            issn = issn_elem.text if issn_elem is not None else None
            records.issns.append(issn)

            # ISSN Linking
            issn_linking_elem = article.find(".//ISSNLinking")
            issn_linking = issn_linking_elem.text if issn_linking_elem is not None else None
            records.issn_linkings.append(issn_linking)

            # Year
            year = pub_date.year
            records.years.append(year)

            # Volume
            volume_elem = journal.find(".//Volume")
            volume = volume_elem.text if volume_elem is not None else None
            records.volumes.append(volume)

            # Issue
            issue_elem = journal.find(".//Issue")
            issue = issue_elem.text if issue_elem is not None else None
            records.issues.append(issue)

            # Pagination
            pagination_elem = article.find(".//MedlinePgn")
            pagination = pagination_elem.text if pagination_elem is not None else None
            records.paginations.append(pagination)

            # Publication types
            publication_type_list = []
            for publication_type in article.findall(".//PublicationType"):
                publication_type_list.append(publication_type.text)
            publication_types_combined = "\n".join(publication_type_list) if publication_type_list else None
            records.publication_types.append(publication_types_combined)

            # Language
            language_elem = article.find(".//Language")
            language = language_elem.text if language_elem is not None else None
            records.languages.append(language)

        for delete_citation in root.findall(".//DeleteCitation"):
            pmid_elem = delete_citation.find(".//PMID")
            pmid = int(pmid_elem.text) if pmid_elem is not None else None
            records.delete_pmids.append(pmid)

    return records

def get_children_text(element: Element) -> str:
    return "".join(element.itertext()) if element is not None else None

def parse_author(author: Element) -> str:
    collective_name = author.find(".//CollectiveName")
    if collective_name is not None:
        return get_children_text(collective_name)

    last_name = author.find(".//LastName")
    initials = author.find(".//Initials")
    if last_name is None:
        raise ValueError("Cannot parse author: LastName and CollectiveName are both missing")
    if initials is None:
        return get_children_text(last_name)
    return f"{get_children_text(last_name)}, {get_children_text(initials)}"


def parse_author_affiliations(author: Element) -> str:
    affiliation_list = []
    for affiliation in author.findall(".//AffiliationInfo"):
        text = get_children_text(affiliation.find(".//Affiliation"))
        if text is not None:
            affiliation_list.append(get_children_text(affiliation.find(".//Affiliation")))
    return "\\n".join(affiliation_list) if affiliation_list else ""

def extract_publication_date(article: Element) -> datetime.date:
    """
    Extracts and formats the publication date from a PubMedArticle element.
    Attempts to format the date as yyyy-mm-dd, or yyyy-mm, or yyyy depending on available information.
    """
    pub_date_elem = article.find(".//PubDate")
    if pub_date_elem is None:
        pmid = article.find(".//PMID").text
        raise ValueError(f"Article with PMID {pmid} has no PubDate element")

    year, month, day = extract_date_components(pub_date_elem)

    if year:
        return parse_date(year, month, day)

    medline_date_elem = pub_date_elem.find("MedlineDate")
    if medline_date_elem is not None:
        return parse_medline_date(medline_date_elem.text)

    pmid = article.find(".//PMID").text
    raise ValueError(f"Unable to parse Pubdate for article with PMID {pmid}.")


def extract_date_components(pub_date_elem: Element) -> Tuple[Optional[str], str, str]:
    """
    Extracts the year, month, and day elements from a PubDate element.

    Returns:
        A tuple containing (year, month, day) where year is optional.
    """
    year_elem = pub_date_elem.find("Year")
    month_elem = pub_date_elem.find("Month")
    day_elem = pub_date_elem.find("Day")

    year = year_elem.text.strip() if year_elem is not None else None
    month = month_elem.text.strip() if month_elem is not None else "01"
    day = day_elem.text.strip() if day_elem is not None else "01"

    return year, month, day


def parse_date(year: str, month: str, day: str) -> datetime.date:
    """
    Attempts to parse the date given the year, month, and day.

    Returns:
        A datetime.date object representing the parsed date.

    Raises:
        ValueError: If the date cannot be parsed.
    """
    try:
        return datetime.datetime.strptime(f"{year} {month} {day}", "%Y %b %d").date()
    except ValueError:
        try:
            return datetime.date(int(year), int(month), int(day))
        except ValueError:
            raise ValueError(f"Cannot parse date: {year}, {month}, {day}")


def parse_medline_date(medline_date_text: str) -> datetime.date:
    """
    Parses a MedlineDate field which can be complex and returns a standardized date format.

    Returns:
        A datetime.date object representing the parsed Medline date.

    Raises:
        ValueError: If the Medline date cannot be parsed.
    """
    if len(medline_date_text) == 4 and medline_date_text.isdigit():
        return datetime.date(int(medline_date_text), 1, 1)

    if " " in medline_date_text:
        year = medline_date_text.split()[0]
        if year.isdigit():
            return datetime.date(int(year), 1, 1)

    try:
        if medline_date_text[:4].isdigit():
            return datetime.date(int(medline_date_text[:4]), 1, 1)
    except ValueError:
        pass

    if medline_date_text[:4].isdigit():
        return datetime.date(int(medline_date_text[:4]), 1, 1)

    if medline_date_text[-4:].isdigit():
        return datetime.date(int(medline_date_text[-4:]), 1, 1)

    raise ValueError(f"Cannot parse Medline date: {medline_date_text}")


def extract_sequence_number(file_name):
    match = re.search(r"n(\d+)\.xml\.gz", file_name)
    if match:
        return int(match.group(1))
    return None
