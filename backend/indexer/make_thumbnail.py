"""Makes one thumbnail in its own process, so a bad photo cannot harm the Indexer.

python -m indexer.make_thumbnail PHOTO OUTPUT
"""

import io
import os
import sys

from PIL import Image, ImageCms, ImageOps

SIZE = 400
# Reading the JPG smaller than twice the thumbnail would make it less sharp.
READ_SIZE = 2 * SIZE


def make_thumbnail(photo: str, output: str) -> None:
    with Image.open(photo, formats=["JPEG"]) as image:
        profile = image.info.get("icc_profile")
        image.draft(None, (READ_SIZE, READ_SIZE))
        upright = ImageOps.exif_transpose(image)
    square = ImageOps.fit(upright, (SIZE, SIZE), Image.Resampling.LANCZOS)
    thumbnail = _to_srgb(square, profile)
    # Pillow would otherwise copy the old colour profile and camera data.
    thumbnail.info.clear()
    with open(output, "wb") as file:
        thumbnail.save(file, "WEBP", quality=75)
        file.flush()
        os.fsync(file.fileno())


def _to_srgb(image: Image.Image, profile: bytes | None) -> Image.Image:
    if profile:
        try:
            converted = ImageCms.profileToProfile(
                image,
                ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                ImageCms.createProfile("sRGB"),  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
                outputMode="RGB",
            )
        except ImageCms.PyCMSError, OSError:
            pass  # a broken profile only makes the colours less exact
        else:
            if converted is not None:
                return converted
    return image.convert("RGB")


if __name__ == "__main__":
    make_thumbnail(sys.argv[1], sys.argv[2])
