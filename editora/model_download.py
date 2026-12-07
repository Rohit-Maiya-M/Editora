"""Download the optional public Qwen GGUF file with size/hash and symlink checks.

The model is never downloaded automatically during app startup or tests.
"""
import argparse
import hashlib
import os
import secrets
import stat
import urllib.parse
import urllib.request

MODEL_URL = "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf"
MODEL_NAME = "Qwen3-4B-Q4_K_M.gguf"
MODEL_SIZE = 2_497_280_256
MODEL_SHA256 = "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "models")


def _hash_file_at(directory_fd, name):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(name, flags, dir_fd=directory_fd)
    digest = hashlib.sha256()
    try:
        with os.fdopen(fd, "rb", closefd=False) as stream:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
    finally:
        os.close(fd)
    return digest.hexdigest()


def _open_model_dir(directory):
    if not os.path.exists(directory):
        try:
            os.mkdir(directory, 0o700)
        except FileExistsError:
            pass
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(directory, flags)
    except OSError as exc:
        raise RuntimeError(f"Model directory must be a real directory, not a symlink: {directory}") from exc
    if not stat.S_ISDIR(os.fstat(fd).st_mode):
        os.close(fd)
        raise RuntimeError(f"Model directory is not a directory: {directory}")
    return fd


def download_model(destination_dir=MODEL_DIR, *, opener=urllib.request.urlopen,
                   url=MODEL_URL, name=MODEL_NAME, expected_size=MODEL_SIZE,
                   expected_sha256=MODEL_SHA256):
    """Download a fixed public model file and return its installed path.

    Existing files are kept untouched: a verified copy is accepted; any other
    existing destination causes an error rather than an overwrite. Temporary
    files and the final link are created relative to a no-follow directory fd.
    """
    if not isinstance(name, str) or name != MODEL_NAME:
        raise RuntimeError("Only the verified model filename is supported.")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise RuntimeError("Model download URL must use HTTPS.")
    os.makedirs(os.path.dirname(os.path.abspath(destination_dir)), exist_ok=True)
    directory_fd = _open_model_dir(destination_dir)
    temporary = None
    try:
        try:
            info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            info = None
        if info is not None:
            if not stat.S_ISREG(info.st_mode):
                raise RuntimeError("Model destination exists but is not a regular file; refusing to overwrite it.")
            digest = _hash_file_at(directory_fd, name)
            if info.st_size == expected_size and digest == expected_sha256:
                return os.path.join(os.path.abspath(destination_dir), name)
            raise RuntimeError("Model destination already exists but does not match the expected size and SHA-256; remove it manually before retrying.")

        temporary = "." + name + ".part-" + secrets.token_hex(8)
        open_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        file_fd = os.open(temporary, open_flags, 0o600, dir_fd=directory_fd)
        digest = hashlib.sha256()
        total = 0
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Editora-local-model-setup/1"})
            with opener(request, timeout=60) as response:
                final_url = response.geturl()
                try:
                    final = urllib.parse.urlsplit(final_url or "")
                    host_ok = final.hostname == "huggingface.co" or bool(final.hostname and final.hostname.endswith(".hf.co"))
                    port_ok = final.port in (None, 443)
                except ValueError:
                    host_ok = port_ok = False
                if final.scheme != "https" or not host_ok or not port_ok or final.username or final.password:
                    raise RuntimeError("Model download redirected outside Hugging Face HTTPS domains; refusing the response.")
                with os.fdopen(file_fd, "wb", closefd=False) as output:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > expected_size:
                            raise RuntimeError("Model download is larger than the expected verified file.")
                        output.write(chunk)
                        digest.update(chunk)
                    output.flush()
                    os.fsync(output.fileno())
        finally:
            os.close(file_fd)
        actual_hash = digest.hexdigest()
        if total != expected_size or actual_hash != expected_sha256:
            raise RuntimeError(
                f"Model verification failed (received {total} bytes; SHA-256 {actual_hash}). "
                "The partial file was removed; no model was installed."
            )
        try:
            os.link(temporary, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd, follow_symlinks=False)
        except FileExistsError as exc:
            raise RuntimeError("Model destination appeared during download; refusing to overwrite it.") from exc
        os.unlink(temporary, dir_fd=directory_fd)
        temporary = None
        try:
            os.fsync(directory_fd)
        except OSError:
            pass
        return os.path.join(os.path.abspath(destination_dir), name)
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary, dir_fd=directory_fd)
            except FileNotFoundError:
                pass
        os.close(directory_fd)


def main():
    parser = argparse.ArgumentParser(description="Download the optional Qwen3 4B GGUF file and verify its SHA-256.")
    parser.parse_args()
    print(f"Downloading {MODEL_NAME} ({MODEL_SIZE:,} bytes, about 2.5 GB) from the public Hugging Face model repository.")
    try:
        path = download_model()
    except (OSError, RuntimeError) as exc:
        raise SystemExit(f"Model download failed: {exc}") from exc
    print(f"Verified model ready: {path}")
    print(f"SHA-256: {MODEL_SHA256}")


if __name__ == "__main__":
    main()
