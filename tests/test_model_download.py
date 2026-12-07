import hashlib
import io
import os
import tempfile
import unittest

from editora import model_download


class Response:
    def __init__(self, payload, url="https://huggingface.co/model"):
        self.payload = io.BytesIO(payload)
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.payload.close()

    def read(self, size=-1):
        return self.payload.read(size)

    def geturl(self):
        return self.url


class ModelDownloadTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.model_dir = os.path.join(self.root, "models")
        self.payload = b"tiny test GGUF placeholder"
        self.digest = hashlib.sha256(self.payload).hexdigest()

    def fake_opener(self, payload=None, url="https://huggingface.co/model"):
        response = Response(self.payload if payload is None else payload, url=url)
        return lambda request, timeout: response

    def install(self, **kwargs):
        options = dict(destination_dir=self.model_dir, opener=self.fake_opener(),
                       expected_size=len(self.payload), expected_sha256=self.digest)
        options.update(kwargs)
        return model_download.download_model(**options)

    def test_download_installs_only_after_verified_hash(self):
        result = self.install()
        self.assertEqual(result, os.path.join(self.model_dir, model_download.MODEL_NAME))
        with open(result, "rb") as stream:
            self.assertEqual(stream.read(), self.payload)
        self.assertEqual(os.listdir(self.model_dir), [model_download.MODEL_NAME])

    def test_bad_hash_removes_partial_and_installs_nothing(self):
        with self.assertRaisesRegex(RuntimeError, "verification failed"):
            self.install(expected_sha256="0" * 64)
        self.assertEqual(os.listdir(self.model_dir), [])

    def test_refuses_symlinked_model_directory(self):
        outside = os.path.join(self.root, "outside")
        os.mkdir(outside)
        os.symlink(outside, self.model_dir)
        with self.assertRaisesRegex(RuntimeError, "not a symlink"):
            self.install()
        self.assertEqual(os.listdir(outside), [])

    def test_refuses_symlinked_model_destination_without_touching_target(self):
        os.mkdir(self.model_dir)
        outside = os.path.join(self.root, "outside.gguf")
        with open(outside, "wb") as stream:
            stream.write(b"keep me")
        os.symlink(outside, os.path.join(self.model_dir, model_download.MODEL_NAME))
        with self.assertRaisesRegex(RuntimeError, "not a regular file"):
            self.install()
        with open(outside, "rb") as stream:
            self.assertEqual(stream.read(), b"keep me")

    def test_verified_existing_file_is_idempotent_and_wrong_file_is_not_overwritten(self):
        os.mkdir(self.model_dir)
        path = os.path.join(self.model_dir, model_download.MODEL_NAME)
        with open(path, "wb") as stream:
            stream.write(self.payload)
        self.assertEqual(self.install(), path)
        with open(path, "wb") as stream:
            stream.write(b"different")
        with self.assertRaisesRegex(RuntimeError, "already exists"):
            self.install()
        with open(path, "rb") as stream:
            self.assertEqual(stream.read(), b"different")

    def test_rejects_redirect_to_non_https(self):
        with self.assertRaisesRegex(RuntimeError, "redirected outside Hugging Face HTTPS domains"):
            self.install(opener=self.fake_opener(url="http://example.test/file"))
        self.assertEqual(os.listdir(self.model_dir), [])

    def test_rejects_https_redirect_outside_hugging_face(self):
        with self.assertRaisesRegex(RuntimeError, "redirected outside Hugging Face HTTPS domains"):
            self.install(opener=self.fake_opener(url="https://not-huggingface.example/file"))
        self.assertEqual(os.listdir(self.model_dir), [])


if __name__ == "__main__":
    unittest.main()
