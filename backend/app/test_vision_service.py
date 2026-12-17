from backend.app.services.vision_service import VisionService
from backend.app.embeddings.image_search import ImageSearch


def main():

    print("\nInitializing services...")

    image_search = ImageSearch()
    vision_service = VisionService()

    print("\nSearching for relevant images...")

    images = image_search.search_images(
        query="Find the diagram explaining the common bus system",
        top_k=2
    )

    print("Images retrieved:", len(images))

    print("\nAnalyzing images using Gemini Vision...\n")

    analyzed_images = vision_service.analyze_images(
        images=images,
        query="Explain the common bus system and its components."
    )

    for index, image in enumerate(analyzed_images, start=1):

        print("=" * 60)

        print("IMAGE:", index)
        print("FILENAME:", image["filename"])
        print("PAGE:", image["page_number"])

        print("\nVISION ANALYSIS:")

        print(image["vision_analysis"])

        if image.get("vision_error"):
            print("\nVISION ERROR:", image["vision_error"])

        print("=" * 60)


if __name__ == "__main__":
    main()