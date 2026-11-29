pypi_release_dates.py <br>
Copyright (c) 2026 Charles Knell  <br>

This is a CLI tool for listing the release versions of one or more PyPI projects and 
the date and time each release was first uploaded, using PyPI's JSON Simple API (PEP 691 / PEP 700).
For a full features list, see pypi_release_dates.py

Usage: <br>
python pypi_release_dates.py PROJECT [PROJECT ...] [--limit N] <br>
python pypi_release_dates.py requests numpy setuptools --limit 5 <br>

Requirements: <br>
﻿certifi==2026.11.20 <br>
charset-normalizer==3.5.3 <br>
idna==3.20 <br>
packaging==26.4 <br>
requests==2.34.2 <br>
urllib3==2.8.0 <br>
 
