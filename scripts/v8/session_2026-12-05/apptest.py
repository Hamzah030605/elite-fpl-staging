import os, sys, re
from streamlit.testing.v1 import AppTest
label, repo = sys.argv[1], sys.argv[2]
os.environ["APP_LABEL"], os.environ["APP_REPO"] = label, repo
at = AppTest.from_file(os.path.expanduser("~/elite-fpl-apps/labelled_app.py"), default_timeout=90).run()
print(label, "| exceptions:", [e.value for e in at.exception] or "none", "| errors:", [e.value for e in at.error] or "none")
banner = [m.value for m in at.markdown if "letter-spacing" in m.value]
print("  banner:", re.sub(r"<[^>]+>", " ", banner[0]).split() and " ".join(re.sub(r"<[^>]+>", " ", banner[0]).split()) if banner else "MISSING")
print("  titles:", [t.value for t in at.title], "| tabs:", [t.label for t in at.tabs][:8])
