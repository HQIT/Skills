#!/usr/bin/env python3
"""Markdown 渲染 PDF MCP server (stdio): HQIT navy or ECNU red."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from mcp.server.fastmcp import FastMCP

from render_hqit_pdf import inspect_pdf, render

mcp = FastMCP(
    "markdown-render-pdf",
    instructions="Render A4 PDFs from Markdown with HQIT navy or ECNU red branding.",
)


def _render(
    markdown_path: str,
    pdf_path: str,
    title: str,
    version: str,
    company: str,
    copyright: str,
    footer_center: str,
    logo_path: str,
    subject: str,
    theme: str,
    brand_body: bool,
) -> dict:
    return render(
        markdown_path=markdown_path,
        pdf_path=pdf_path or None,
        title=title,
        version=version,
        company=company or None,
        copyright=copyright or None,
        footer_center=footer_center or "内部评审文件",
        logo_path=logo_path or None,
        subject=subject,
        theme=theme,
        brand_body=brand_body,
    )


@mcp.tool()
def render_hqit_pdf(
    markdown_path: str,
    pdf_path: str = "",
    title: str = "",
    version: str = "",
    theme: str = "hqit",
    company: str = "",
    copyright: str = "",
    footer_center: str = "内部评审文件",
    logo_path: str = "",
    subject: str = "",
    brand_body: bool = True,
) -> dict:
    """Render Markdown to A4 PDF. theme=hqit (navy, HQIT) or ecnu (red, 华东师范大学)."""
    return _render(
        markdown_path, pdf_path, title, version, company, copyright,
        footer_center, logo_path, subject, theme or "hqit", brand_body,
    )


@mcp.tool()
def render_ecnu_pdf(
    markdown_path: str,
    pdf_path: str = "",
    title: str = "",
    version: str = "",
    company: str = "",
    copyright: str = "",
    footer_center: str = "内部评审文件",
    logo_path: str = "",
    subject: str = "",
    brand_body: bool = True,
) -> dict:
    """Render Markdown to A4 PDF with ECNU red theme, 华东师范大学 logo and copyright."""
    return _render(
        markdown_path, pdf_path, title, version, company, copyright,
        footer_center, logo_path, subject, "ecnu", brand_body,
    )


@mcp.tool()
def inspect_hqit_pdf(pdf_path: str) -> dict:
    """Inspect a PDF: page count, embedded fonts, first/last page text."""
    return inspect_pdf(pdf_path)


if __name__ == "__main__":
    mcp.run(transport="stdio")
