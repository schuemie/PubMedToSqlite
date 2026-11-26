from dataclasses import dataclass
from typing import Optional

import yaml


@dataclass
class Settings:
    sqlite_path: str = "pubmed.sqlite"
    xml_folder: str = "xml"
    log_path: str = "pubmed_to_sqlite.log"


def load_settings(path: Optional[str]) -> Settings:
    if path is None:
        return Settings()
    with open(path) as file:
        config = yaml.safe_load(file) or {}
    if not isinstance(config, dict):
        raise ValueError(f"Config file {path} must contain a mapping of keys to values")
    unknown = set(config) - set(Settings.__dataclass_fields__)
    if unknown:
        raise ValueError(f"Unknown settings in {path}: {', '.join(sorted(unknown))}")
    return Settings(**config)
