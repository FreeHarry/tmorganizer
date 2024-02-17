# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
This sub package contains the model definitions for the various languages.
Do loading all sub modules into its namespace!

Remarks:
- The regular expressions within the models can also be a list of regular
  expressions!
- Searching for 'title' and 'scheme' based on the following text assumptions
  regarding the assignment definition in the meeting program. It can have the
  format:
  - 'Title(Minutes):Scheme' or
  - 'Title:(Minutes)Scheme' or
  - 'Title:Scheme(Minutes)' or
  - 'Title:Scheme'
"""

# Load all sub modules in the namespace
from . import en, de, pt, tr  # isort: skip # noqa: F401
