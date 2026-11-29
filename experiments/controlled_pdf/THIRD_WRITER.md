# Third writer

`pdflatex` is installed from `texlive-latex-base`. `xelatex` is not installed. A one-page document that loads `fontspec` stops with `File fontspec.sty not found` (`/tmp/embed.log` on {cloud-vm}). pdfTeX therefore cannot embed the six pinned TrueType fonts from this small install.

The third writer is PyMuPDF. LibreOffice and ReportLab stay in the run.
