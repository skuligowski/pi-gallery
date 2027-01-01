"""Makes the thumbnail and preview of one video and prints its date as JSON. Runs in
its own process, so a bad video cannot harm the Indexer.

python -m indexer.process_video VIDEO THUMBNAIL PREVIEW
"""

import json
import sys
from datetime import datetime

import av
from av.container import InputContainer
from PIL import Image, ImageOps

THUMBNAIL_SIZE = 400
PREVIEW_SIZE = 1600
SECOND = 1_000_000  # in the time unit of a video file


def process_video(video: str, thumbnail: str, preview: str) -> None:
    # A video file can name other files or addresses to read; allow no network.
    with av.open(video, options={"protocol_whitelist": "file"}) as container:
        taken_at = _date(container.metadata)
        frame = _frame(container)
        # One thread: the default takes every processor core.
        picture = frame.to_image(threads=1).rotate(frame.rotation, expand=True)
    square = ImageOps.fit(
        picture, (THUMBNAIL_SIZE, THUMBNAIL_SIZE), Image.Resampling.LANCZOS
    )
    square.save(thumbnail, "WEBP", quality=75)
    # Unlike fit, this never enlarges a small video.
    picture.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE), Image.Resampling.LANCZOS)
    picture.save(preview, "WEBP", quality=75)
    print(json.dumps({"taken_at": taken_at}))


def _frame(container: InputContainer) -> av.VideoFrame:
    """The frame at 1 second, because the first is often dark or blurred. The first
    one when the video is shorter."""
    stream = container.streams.best("video")
    if not isinstance(stream, av.VideoStream):
        raise ValueError("has no picture")
    stream.codec_context.thread_count = 1
    start = container.start_time or 0
    container.seek(start + SECOND)
    for frame in container.decode(stream):
        if frame.time is None or frame.time >= (start + SECOND) / SECOND:
            return frame
    container.seek(start)
    for frame in container.decode(stream):
        return frame
    raise ValueError("has no picture")


def _date(tags: dict[str, str]) -> str | None:
    # iPhones: the phone's clock with its zone. The clock is kept, as for photos.
    if date := _parse(tags.get("com.apple.quicktime.creationdate")):
        return date.strftime("%Y-%m-%dT%H:%M:%S")
    # Other phones: only UTC.
    if date := _parse(tags.get("creation_time")):
        return date.strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def _parse(value: str | None) -> datetime | None:
    try:
        # PyAV joins the values with ";" when a file has the same tag twice.
        date = datetime.fromisoformat((value or "").split(";")[0])
    except ValueError:
        return None
    # An unset clock gives 1904 or 1970.
    return date if date.year > 1970 else None


if __name__ == "__main__":
    process_video(*sys.argv[1:])
