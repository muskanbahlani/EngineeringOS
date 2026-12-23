"""Downloads the embedding model from Docker Hub and checks that it is the right file.

If you change the model, also change EMBEDDING_MODEL in backend/app/documents/embed.py,
and upload all documents again. Numbers from two models cannot be compared.
"""

import hashlib
import json
import sys
import urllib.request

REPOSITORY = "ai/embeddinggemma"  # tag 300M-Q8_0, about 330 MB
SHA256 = "a0f7b4e13c397a6e1b32c2de75b1f65a14c92ec524d5f674d94a4290a1c4969b"
LOGIN = (
    "https://auth.docker.io/token?service=registry.docker.io"
    f"&scope=repository:{REPOSITORY}:pull"
)
FILE = f"https://registry-1.docker.io/v2/{REPOSITORY}/blobs/sha256:{SHA256}"


def main(target: str) -> None:
    # Docker Hub gives everyone a free pass to read public files.
    with urllib.request.urlopen(LOGIN, timeout=30) as answer:
        token = json.load(answer)["token"]
    request = urllib.request.Request(FILE)
    # "Unredirected" means that the pass is not sent on to the storage server.
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    checksum = hashlib.sha256()
    with (
        urllib.request.urlopen(request, timeout=60) as answer,
        open(target, "wb") as file,
    ):
        while part := answer.read(1024 * 1024):
            checksum.update(part)
            file.write(part)
    if checksum.hexdigest() != SHA256:
        sys.exit("The downloaded model is damaged or was changed. Try again.")


if __name__ == "__main__":
    main(sys.argv[1])
