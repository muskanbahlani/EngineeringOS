import hashlib
import io

import download_model
import pytest

MODEL = b"0123456789" * 10


@pytest.fixture
def server(monkeypatch, tmp_path):
    """Pretends to be Docker Hub. It cuts the connection after "limit" bytes."""

    class Server:
        limit = 40
        knows_ranges = True
        target = tmp_path / "model.gguf"

        def __init__(self):
            self.starts = []

        def open(self, request, timeout):
            if request == download_model.LOGIN:
                return io.BytesIO(b'{"token": "free-pass"}')
            start = int(request.get_header("Range")[6:-1]) if self.knows_ranges else 0
            self.starts.append(start)
            answer = io.BytesIO(MODEL[start : start + self.limit])
            answer.status = 206 if self.knows_ranges else 200
            return answer

    fake = Server()
    monkeypatch.setattr(download_model.urllib.request, "urlopen", fake.open)
    monkeypatch.setattr(download_model.time, "sleep", lambda _: None)
    monkeypatch.setattr(download_model, "SIZE", len(MODEL))
    sha256 = hashlib.sha256(MODEL).hexdigest()
    monkeypatch.setattr(download_model, "SHA256", sha256)
    return fake


def test_a_cut_download_goes_on_where_it_stopped(server):
    download_model.main(server.target)

    assert server.starts == [0, 40, 80]
    assert server.target.read_bytes() == MODEL


def test_a_server_that_sends_the_whole_file_again(server):
    server.knows_ranges = False
    with pytest.raises(SystemExit, match="could not be downloaded"):
        download_model.main(server.target)
    assert server.target.read_bytes() == MODEL[:40]  # not glued together

    server.limit = 100
    download_model.main(server.target)
    assert server.target.read_bytes() == MODEL


def test_a_wrong_file_is_refused(server, monkeypatch):
    monkeypatch.setattr(download_model, "SHA256", "something else")

    with pytest.raises(SystemExit, match="not the right model"):
        download_model.main(server.target)
