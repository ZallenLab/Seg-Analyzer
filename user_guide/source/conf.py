# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import sys
sys.path.insert(0, os.path.abspath('../..'))  # Adjust if needed

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'Seg Analyzer'
copyright = '2026, Corey L. Elowsky, Hannah K. Ulman, Michael F. Moubarak, and Jennifer A. Zallen'
author = 'Corey Elowsky, Hannah Ulman, Michael Moubarak, and Jennifer Zallen'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
	'sphinx.ext.autodoc',
	'sphinx.ext.napoleon',
	'sphinx.ext.mathjax',
	'myst_parser'
]

exclude_patterns = []



# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'sphinx_rtd_theme'
html_static_path = ['_static']
html_css_files = [
	'custom.css',
]


# set your logo
html_logo = "_static/logo.png" 


latex_elements = {
    'extraclassoptions': 'openany',
    'fncychap': '',
    'preamble': r'''
\geometry{margin=0.75in}
\usepackage{array}
\usepackage{longtable}
\usepackage{etoolbox}
% keep note/warning boxes on one page
\newlength{\savedparskip}
\BeforeBeginEnvironment{sphinxadmonition}{\par\setlength{\savedparskip}{\parskip}\noindent\begin{minipage}{\linewidth}\setlength{\parskip}{\savedparskip}}
\AfterEndEnvironment{sphinxadmonition}{\end{minipage}\par\vspace{0.5\baselineskip}}

\setlength{\emergencystretch}{3em}
\DeclareUnicodeCharacter{22A5}{\ensuremath{\perp}}
\usepackage{titlesec}
\titleformat{\chapter}[hang]{\normalfont\Huge\bfseries}{\thechapter}{20pt}{}
\titlespacing*{\chapter}{0pt}{0pt}{20pt}
\fancypagestyle{normal}{\fancyhf{}\fancyfoot[LE,RO]{\thepage}\renewcommand{\headrulewidth}{0pt}\renewcommand{\footrulewidth}{0pt}}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[LE,RO]{\thepage}\renewcommand{\headrulewidth}{0pt}\renewcommand{\footrulewidth}{0pt}}
''',
    'maketitle': r'''
\thispagestyle{empty}
\begin{center}
\vspace*{3cm}
{\Huge\bfseries Seg Analyzer \par}
\vspace{1cm}
{\Large Version 1.0 \par}
\vspace{2cm}
{\Large\bfseries Corey Elowsky \\ Hannah Ulman \\ Michael Moubarak \\ Jennifer Zallen \par}
\vspace{2cm}
\begin{minipage}{0.75\textwidth}
\centering
\large Seg Analyzer is a napari plugin designed for comprehensive processing and quantitative analysis of 2D+t membrane-labeled epithelial cell images.
\par\vspace{1cm}
Seg Analyzer is described in ``\textbf{Seg Analyzer: An integrated software for cell segmentation and analysis of epithelial dynamics},'' Corey L. Elowsky, Lila Neahring, Hannah K. Ulman, Claire A. Looney, Meriel J. McGovern, Cenk Akiz, Kazi R. Hossain, Michael F. Moubarak, and Jennifer A. Zallen, \textit{bioRxiv} (2026).
\end{minipage}
\end{center}
\clearpage
''',
}





latex_documents = [
    ('index', 'SegAnalyzer.tex', 'Seg Analyzer',
     r'Corey Elowsky \\ Hannah Ulman \\ Michael Moubarak \\ Jennifer Zallen',
     'manual'),
]
