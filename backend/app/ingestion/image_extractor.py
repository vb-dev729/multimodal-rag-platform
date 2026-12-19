import pymupdf
import os
import re
import tempfile
import uuid


def extract_images_from_pdf(
    pdf_bytes: bytes,
    filename: str,
    output_dir: str | None = None
):

    document = pymupdf.open(
        stream=pdf_bytes,
        filetype="pdf"
    )

    safe_filename = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        os.path.splitext(filename)[0]
    )

    if output_dir is None:
        document_folder = tempfile.mkdtemp(
            prefix=f"contextiq_{safe_filename}_"
        )
    else:
        document_folder = os.path.join(
            output_dir,
            f"{safe_filename}_{uuid.uuid4().hex[:8]}"
        )
        os.makedirs(
            document_folder,
            exist_ok=True
        )

    extracted_images = []

    for page_index in range(len(document)):

        page = document[page_index]

        images = page.get_images(full=True)

        for image_index, image_info in enumerate(images):

            xref = image_info[0]

            image_data = document.extract_image(xref)

            image_bytes = image_data["image"]
            image_extension = image_data["ext"]

            image_filename = (
                f"page_{page_index + 1}_"
                f"image_{image_index + 1}."
                f"{image_extension}"
            )

            image_path = os.path.join(
                document_folder,
                image_filename
            )

            with open(image_path, "wb") as image_file:
                image_file.write(image_bytes)

            extracted_images.append({

                "filename": image_filename,

                "image_path": image_path,

                "document_name": filename,

                "page_number": page_index + 1,

                "image_index": image_index + 1,

                "width": image_data["width"],

                "height": image_data["height"],

                "format": image_extension,

                "size_bytes": len(image_bytes)

            })

    document.close()

    return extracted_images