"""Downloads the embedding model from Docker Hub and checks that it is the right file.

If you change the model, also change EMBEDDING_MODEL in backend/app/documents/embed.py,
and upload all documents again. Numbers from two models cannot be compared.
"""

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

REPOSITORY = "ai/embeddinggemma"  # tag 300M-Q8_0, about 330 MB
SHA256 = "a0f7b4e13c397a6e1b32c2de75b1f65a14c92ec524d5f674d94a4290a1c4969b"
SIZE = 328_577_056  # bytes
LOGIN = (
    "https://auth.docker.io/token?service=registry.docker.io"
    f"&scope=repository:{REPOSITORY}:pull"
)
FILE = f"https://registry-1.docker.io/v2/{REPOSITORY}/blobs/sha256:{SHA256}"
MAX_TRIES = 8


def download(target: Path) -> None:
    """Get the part of the file that is still missing."""
    # Docker Hub gives everyone a free pass to read public files. It ends after a few
    # minutes, so every try gets a new one.
    with urllib.request.urlopen(LOGIN, timeout=30) as answer:
        token = json.load(answer)["token"]
    done = target.stat().st_size
    request = urllib.request.Request(FILE, headers={"Range": f"bytes={done}-"})
    # "Unredirected" means that the pass is not sent on to the storage server.
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    answer = urllib.request.urlopen(request, timeout=60)
    # 206 means "here is the rest". Any other answer is the whole file again.
    mode = "ab" if answer.status == 206 else "wb"
    with answer, target.open(mode) as file:
        while part := answer.read(1024 * 1024):
            file.write(part)


def main(target: Path) -> None:
    target.touch()
    for attempt in range(1, MAX_TRIES + 1):
        try:
            download(target)
            problem = "the connection was cut"
        except OSError as error:  # also covers every error of urllib
            problem = str(error)
        size = target.stat().st_size
        if size >= SIZE:
            break
        # A cut connection gives no error, so the size is the only sign of it.
        print(f"Try {attempt}: {size:,} of {SIZE:,} bytes, {problem}", flush=True)
        time.sleep(min(2**attempt, 30))
    else:
        sys.exit("The model could not be downloaded. Check the internet and try again.")

    with target.open("rb") as file:
        checksum = hashlib.file_digest(file, "sha256").hexdigest()
    if checksum != SHA256:
        sys.exit(f"This is not the right model file: {size:,} bytes, {checksum}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
