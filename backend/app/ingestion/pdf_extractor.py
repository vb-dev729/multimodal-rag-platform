import pymupdf


def extract_text_from_pdf(pdf_bytes: bytes):

    """
    Extract text from every page of a PDF.

    Args:
        pdf_bytes: PDF file contents in bytes.

    Returns:
        Dictionary containing extracted pages and PDF metadata.
    """

    if not pdf_bytes:
        raise ValueError("Uploaded PDF is empty.")

    try:

        with pymupdf.open(
            stream=pdf_bytes,
            filetype="pdf"
        ) as document:

            if document.is_encrypted:
                raise ValueError(
                    "Password-protected PDFs are not supported yet."
                )

            extracted_pages = []

            for page_number, page in enumerate(document):

                text = page.get_text("text")

                extracted_pages.append({
                    "page_number": page_number + 1,
                    "text": text
                })

            metadata = document.metadata

            return {
                "total_pages": len(document),
                "metadata": metadata,
                "pages": extracted_pages
            }

    except ValueError:
        raise

    except Exception as error:

        raise ValueError(
            f"Could not process PDF: {str(error)}"
        ) from error