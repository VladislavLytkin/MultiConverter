"""Регистрация всех конвертеров. Новый конвертер = новый класс + строка здесь."""
from ..core.registry import registry
from .code_html import CodeToHtml, MarkdownToHtml, NotebookToHtml, ProjectToHtml
from .html_pdf import HtmlToPdf
from .images import ImageConverter, PdfToImages
from .pdf_compress import PdfCompress
from .libreoffice import LibreOfficeConverter
from .office import ExcelConverter, PowerPointConverter, WordConverter

_ALL = [CodeToHtml, MarkdownToHtml, NotebookToHtml, ProjectToHtml, HtmlToPdf,
        ImageConverter, PdfToImages, PdfCompress, WordConverter, ExcelConverter, PowerPointConverter, LibreOfficeConverter]


def load_all():
    if not registry.converters:
        for cls in _ALL:
            registry.register(cls())
    return registry
