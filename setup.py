#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
The setup module for this project.

See:
https://packaging.python.org/en/latest/distributing.html
https://setuptools.readthedocs.io/en/latest/setuptools.html
https://github.com/pypa/sampleproject
"""

import os
import sys

from setuptools import setup, find_packages

from tmorganizer import PKG_INFO

HERE = os.path.abspath(os.path.dirname(__file__))


def get_file_content(fname, encoding='utf-8'):
    with open(os.path.join(HERE, fname), encoding=encoding) as f:
        return f.read()

#=============================================================================#


# Build setup
setup(
    name=PKG_INFO["name"],
    version=PKG_INFO["version"],
    description=PKG_INFO["description"],
    long_description=get_file_content("README.md"),
    long_description_content_type='text/markdown',
    url=PKG_INFO["url"],
    author=PKG_INFO["author"],
    author_email=PKG_INFO["author_email"],
    maintainer=PKG_INFO["maintainer"],
    license=PKG_INFO["license"],
    classifiers=PKG_INFO["classifiers"],
    keywords=PKG_INFO["keywords"],
    project_urls={},
    packages=find_packages(),
    install_requires=[],
    python_requires=PKG_INFO["python_requires"],
    include_package_data=True,
    package_data={},
    data_files=[],
    scripts=[],
    entry_points={},
    console_scripts={},
    zip_safe=False,
    test_suite='tests',
)
