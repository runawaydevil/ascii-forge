"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations


class MultipartError(ValueError):
    pass


def parse_content_type(header: str | None) -> tuple[str, dict[str, str]]:
    if not header:
        return "", {}
    pieces = header.split(";")
    mime = pieces[0].strip().lower()
    params: dict[str, str] = {}
    for piece in pieces[1:]:
        if "=" not in piece:
            continue
        key, _, value = piece.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
            value = value[1:-1].replace('\\"', '"')
        params[key] = value
    return mime, params


def _parse_headers(block: bytes) -> dict[str, str]:
    headers: dict[str, str] = {}
    for raw in block.split(b"\r\n"):
        if not raw or b":" not in raw:
            continue
        name, _, value = raw.partition(b":")
        headers[name.decode("latin-1").strip().lower()] = value.decode("latin-1").strip()
    return headers


def parse_multipart(body: bytes, boundary: str) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
    if not boundary:
        raise MultipartError("Missing multipart boundary.")

    marker = b"--" + boundary.encode("latin-1")
    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes]] = {}

    start = body.find(marker)
    if start < 0:
        raise MultipartError("Malformed multipart payload.")

    cursor = start + len(marker)
    while True:
        if body[cursor:cursor + 2] == b"--":
            break
        if body[cursor:cursor + 2] == b"\r\n":
            cursor += 2
        elif body[cursor:cursor + 1] == b"\n":
            cursor += 1
        else:
            raise MultipartError("Malformed multipart delimiter.")

        nxt = body.find(marker, cursor)
        if nxt < 0:
            raise MultipartError("Unterminated multipart payload.")

        segment = body[cursor:nxt]
        if segment.endswith(b"\r\n"):
            segment = segment[:-2]
        elif segment.endswith(b"\n"):
            segment = segment[:-1]

        split = segment.find(b"\r\n\r\n")
        if split < 0:
            split = segment.find(b"\n\n")
            head, payload = (segment[:split], segment[split + 2:]) if split >= 0 else (segment, b"")
        else:
            head, payload = segment[:split], segment[split + 4:]

        headers = _parse_headers(head.replace(b"\n", b"\r\n").replace(b"\r\r\n", b"\r\n"))
        _, params = parse_content_type(headers.get("content-disposition"))
        name = params.get("name")
        if name:
            filename = params.get("filename")
            if filename is not None:
                files[name] = (filename, payload)
            else:
                fields[name] = payload.decode("utf-8", "replace")

        cursor = nxt + len(marker)

    return fields, files
