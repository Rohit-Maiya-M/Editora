"""Publishing. Two adapters.
ManualHandoff: Writes the upload pack and the owner's steps. Never touches any site.
KdpLiveAdapter: not implemented and not live-tested. Raises on every call. A named placeholder so the
pipeline shape is clear; it must never be reported as tested. KDP's terms on automated access are unresolved
(no ban is claimed). Publishing in this build is a manual step done by the owner."""
import json, os

class NotPermitted(RuntimeError): pass

class KdpLiveAdapter:
    def submit(self, *a, **k):
        raise NotPermitted("live KDP submission is unavailable in this build: not implemented, not live-tested; the owner uploads manually")

class ManualHandoff:
    def __init__(self, run): self.run = run
    def prepare(self, meta, out_dir):
        if self.run.state.get("submitted"):
            raise NotPermitted("state says a book was already submitted; refusing to prepare another (one test book only)")
        steps = ["Sign in to KDP yourself in your own browser. Do not share the password.",
                 "Create one new paperback. Enter the title, subtitle, author and description from listing.md.",
                 "AI question: answer truthfully (see listing.md). Text in this draft was AI-assisted or AI-drafted.",
                 "Upload interior.pdf and cover_fullwrap.pdf. Run KDP's previewer and read every warning.",
                 "Check the price in KDP's own calculator before you set it.",
                 "Stop. Review everything. Press Publish yourself only if you are satisfied.",
                 "Then run: python -m editora.agent mark-submitted  (stops the tool from preparing a second book)."]
        with open(os.path.join(out_dir, "OWNER_STEPS.md"), "w") as f:
            f.write("# Owner steps (manual upload)\n\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)) + "\n")
        return steps
