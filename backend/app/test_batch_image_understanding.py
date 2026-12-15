import json
import time

from pathlib import Path

from backend.app.ingestion.image_extractor import (
    extract_images_from_pdf
)

from backend.app.services.image_understanding import (
    ImageUnderstandingService
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PDF_PATH = Path(r"C:\Users\HP\Downloads\DSCA-PartA.pdf")

OUTPUT_DIR = Path("backend/storage")

RESULTS_FILE = OUTPUT_DIR / "image_descriptions.json"


# --------------------------------------------------
# SAVE RESULTS
# --------------------------------------------------

def save_results(results):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(RESULTS_FILE, "w", encoding="utf-8") as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False
        )


# --------------------------------------------------
# LOAD EXISTING CHECKPOINT
# --------------------------------------------------

def load_results():

    if RESULTS_FILE.exists():

        with open(RESULTS_FILE, "r", encoding="utf-8") as file:

            return json.load(file)

    return []


# --------------------------------------------------
# GENERATE UNIQUE IMAGE ID
# --------------------------------------------------

def generate_image_id(image):

    return (
        f"{image['document_name']}_"
        f"page_{image['page_number']}_"
        f"image_{image['image_index']}"
    )


# --------------------------------------------------
# MAIN BATCH PROCESSING
# --------------------------------------------------

def main():

    if not PDF_PATH.exists():

        raise FileNotFoundError(
            f"PDF not found: {PDF_PATH}"
        )

    print("\nReading PDF...")

    with open(PDF_PATH, "rb") as pdf_file:

        pdf_bytes = pdf_file.read()


    # Extract images

    print("\nExtracting images...")

    images = extract_images_from_pdf(
        pdf_bytes=pdf_bytes,
        filename=PDF_PATH.name
    )

    print("Total Images Found:", len(images))


    # Initialize Gemini Vision

    image_service = ImageUnderstandingService()


    # Load previous results

    results = load_results()

    processed_ids = {
        item["image_id"]
        for item in results
        if item.get("status") == "success"
    }

    print(
        "\nPreviously Processed Images:",
        len(processed_ids)
    )


    successful = 0
    failed = 0
    skipped = 0


    # Process images one by one

    for index, image in enumerate(images, start=1):

        image_id = generate_image_id(image)

        print("\n" + "=" * 60)

        print(
            f"Processing Image {index}/{len(images)}"
        )

        print("Filename:", image["filename"])
        print("Page:", image["page_number"])


        # Skip previously processed images

        if image_id in processed_ids:

            print("Already processed. Skipping.")

            skipped += 1

            continue


        try:

            description = image_service.describe_image(
                image_path=image["image_path"]
            )


            # Structured result

            record = {

                "image_id": image_id,

                "document_name": image["document_name"],

                "page_number": image["page_number"],

                "image_filename": image["filename"],

                "image_path": image["image_path"],

                "image_index": image["image_index"],

                "width": image["width"],

                "height": image["height"],

                "format": image["format"],

                "size_bytes": image["size_bytes"],

                "description": description,

                "status": "success"

            }


            results.append(record)


            # Save immediately after every success

            save_results(results)

            processed_ids.add(image_id)

            successful += 1

            print("\nDescription generated successfully!")

            print("\nDescription Preview:")

            print(description[:400])


        except Exception as error:

            failed += 1

            print("\nImage Processing Failed!")

            print("Error:", error)


        # Small delay between API calls

        time.sleep(1)


    # Final summary

    print("\n" + "=" * 60)

    print("BATCH IMAGE UNDERSTANDING COMPLETED")

    print("=" * 60)

    print("Total Images:", len(images))

    print("Successfully Processed:", successful)

    print("Skipped:", skipped)

    print("Failed:", failed)

    print("Total Successful Records:", len(results))

    print("\nResults Saved At:", RESULTS_FILE)


if __name__ == "__main__":

    main()