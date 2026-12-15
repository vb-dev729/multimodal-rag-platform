import os

from backend.app.ingestion.image_extractor import (
    extract_images_from_pdf
)


PDF_PATH = r"C:\Users\HP\Downloads\DSCA-PartA.pdf"


with open(PDF_PATH, "rb") as pdf_file:
    pdf_bytes = pdf_file.read()


images = extract_images_from_pdf(
    pdf_bytes=pdf_bytes,
    filename=PDF_PATH
)


print("\nImage Extraction Results")

print("Total Images:", len(images))

for image in images:

    print("\n--------------------------")

    print("Filename:", image["filename"])

    print("Page:", image["page_number"])

    print("Dimensions:",
          image["width"], "x", image["height"])

    print("Format:", image["format"])

    print("Size:", image["size_bytes"], "bytes")

    print("Saved At:", image["image_path"])


print("\nImage extraction test completed.")