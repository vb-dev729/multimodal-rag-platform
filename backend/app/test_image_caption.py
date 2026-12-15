from pathlib import Path

from backend.app.services.image_caption_service import ImageCaptionService


# Directory containing extracted images
IMAGE_DIRECTORY = Path("backend/storage/extracted_images")

# Supported image formats
SUPPORTED_FORMATS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp"
}

# Find extracted images recursively
image_paths = [
    path
    for path in IMAGE_DIRECTORY.rglob("*")
    if path.is_file() and path.suffix.lower() in SUPPORTED_FORMATS
]

if not image_paths:
    raise FileNotFoundError(
        "No extracted images found. Check your image extraction directory."
    )

# Select the first image
image_path = image_paths[0]

print("\nSelected Image:", image_path)

# Initialize service
caption_service = ImageCaptionService()

# Generate description
description = caption_service.generate_description(
    str(image_path)
)

print("\n========== IMAGE DESCRIPTION ==========\n")
print(description)
print("\n========================================")

print("\nImage caption generation test passed!")