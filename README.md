pypi_release_dates.py
Copyright (c) 2026 Charles Knell

This is a CLI tool for listing the release versions of one or more PyPI projects and 
the date and time each release was first uploaded, using PyPI's JSON Simple API (PEP 691 / PEP 700).
For a full features list, see pypi_release_dates.py

Usage:
python pypi_release_dates.py PROJECT [PROJECT ...] [--limit N]
python pypi_release_dates.py requests numpy setuptools --limit 5

Requirements:
﻿certifi==2026.11.20
charset-normalizer==3.5.3
idna==3.20
packaging==26.4
requests==2.34.2
urllib3==2.8.0
 
