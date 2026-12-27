"""Pictures for custom:diashow-card: finds them in Home Assistant's media and shrinks them.

Photos from a phone or camera have 12 megapixels or more. An old tablet has
too little memory for several of those, so it gets a smaller copy.
"""
import asyncio
import io
import logging
import time

import render

try:
    from PIL import Image, ImageOps
except ImportError:  # the pictures are then sent as they are
    Image = None

LOG = logging.getLogger("slides")
MAX_FOLDERS = 500      # as in the card
PARALLEL = 5
MAX_SIDE = 2048        # the width of an iPad's Retina screen
MAX_BYTES = 80 * 1024 * 1024
LIST_SECONDS = 20      # several tablets that start a round together share one list


def is_image(item):
    return item.get("media_class") == "image" or (item.get("media_content_type") or "").startswith("image/")


class Slides:
    def __init__(self, hass):
        self.hass = hass
        self.sources = {}   # id -> {"folder", "subfolders", "images"}, from the rendered cards
        self._ids = {}      # id -> {picture id: media source or path}
        self._tasks = {}    # id -> (start time, task that lists the pictures)
        self._one = asyncio.Semaphore(1)  # shrink one picture at a time: it takes memory and time

    async def pictures(self, sid):
        """{"list": [picture id, or address of a picture elsewhere], "error": text}"""
        source = self.sources[sid]
        started, task = self._tasks.get(sid, (0, None))
        if not task or (task.done() and time.time() - started > LIST_SECONDS):
            task = asyncio.ensure_future(self._list(sid, source))
            self._tasks[sid] = (time.time(), task)
        return await asyncio.shield(task)

    async def _list(self, sid, source):
        found, error = list(source["images"]), ""
        if source["folder"]:
            try:
                more, error = await self._folder(source["folder"], source["subfolders"])
                found += more
            except Exception as e:  # noqa: BLE001 - shown on the card
                LOG.warning("slideshow folder %s: %s", source["folder"], e)
                error = "Can't read folder: %s" % (e or type(e).__name__)
                if not found:
                    return {"list": [], "error": error}
        ids, out = {}, []
        for item in found:
            if item.startswith(("http://", "https://", "data:image/")):
                out.append(item)
            else:
                pid = render.h12(item)
                ids[pid] = item
                out.append(pid)
        self._ids[sid] = ids
        return {"list": out, "error": error}

    async def _browse(self, mid):
        res = await self.hass.call({"type": "media_source/browse_media", "media_content_id": mid}, timeout=30)
        kids = (res or {}).get("children") or []
        return ([k["media_content_id"] for k in kids if is_image(k)],
                [k["media_content_id"] for k in kids if not is_image(k) and k.get("can_expand")], len(kids))

    async def _folder(self, folder, subfolders):
        images, folders, count = await self._browse(folder)
        direct = bool(folders)
        if subfolders:
            seen, queue = {folder} | set(folders), folders[:MAX_FOLDERS]
            pos = 0
            while pos < len(queue):
                batch = queue[pos:pos + PARALLEL]
                pos += len(batch)
                for res in await asyncio.gather(*[self._browse(f) for f in batch], return_exceptions=True):
                    if isinstance(res, BaseException):
                        continue   # an unreadable subfolder is skipped
                    images += res[0]
                    for f in res[1]:
                        if f not in seen and len(queue) < MAX_FOLDERS:
                            seen.add(f)
                            queue.append(f)
        if images:
            return images, ""
        if not count:
            return images, "The folder is empty"
        if not direct:
            return images, "No images in this folder, only other files"
        if subfolders:
            return images, "No images in this folder or its subfolders"
        return images, 'No images in this folder, only subfolders. Turn on "Include subfolders" to show their images.'

    async def url(self, sid, pid):
        """Where to get a picture. Only pictures from the card's list are served."""
        item = self._ids[sid][pid]
        if item.startswith("media-source://"):
            # The link is signed and expires, so ask for it right before use.
            res = await self.hass.call({"type": "media_source/resolve_media", "media_content_id": item})
            item = res["url"]
        if not item.startswith(("/", "http://", "https://")) or item.startswith("//"):
            raise ValueError("can't open %s" % item)
        return item

    async def shrink(self, body, ctype):
        if Image is None or ctype == "image/svg+xml":
            return body, ctype
        async with self._one:
            try:
                return await asyncio.get_running_loop().run_in_executor(None, shrink, body, ctype)
            except Exception as e:  # noqa: BLE001 - let the browser try the original
                LOG.info("picture not resized: %s", e)
                return body, ctype


def shrink(body, ctype):
    """The picture upright, at most MAX_SIDE wide and high, in a format every browser knows."""
    im = Image.open(io.BytesIO(body))
    turned = im.getexif().get(0x0112, 1) != 1
    if max(im.size) <= MAX_SIDE and not turned and im.format in ("JPEG", "PNG", "GIF"):
        return body, ctype
    icc = im.info.get("icc_profile") if im.mode in ("RGB", "RGBA") else None
    im.draft("RGB", (MAX_SIDE, MAX_SIDE))   # JPEG: decode at a lower resolution, much faster
    im = ImageOps.exif_transpose(im)
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im.convert("RGBA").save(out, "PNG", icc_profile=icc)
        return out.getvalue(), "image/png"
    im.convert("RGB").save(out, "JPEG", quality=85, icc_profile=icc)
    return out.getvalue(), "image/jpeg"
