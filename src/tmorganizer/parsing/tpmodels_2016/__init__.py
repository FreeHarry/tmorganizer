"""The language-specific tree parser models; all submodules are loaded.

Remarks:
- The regular expressions within the tree parser models can also be a list of
regular expressions!
- Searching for 'title' and 'scheme' based on the following text assumptions
regarding the assignment definition in the meeting programme. It can have the
format:
- 'Title(Minutes):Scheme' or
- 'Title:(Minutes)Scheme' or
- 'Title:Scheme(Minutes)' or
- 'Title:Scheme'
"""

from . import de, en, pt, tr

__all__ = ["de", "en", "pt", "tr"]
