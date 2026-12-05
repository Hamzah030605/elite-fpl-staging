import os
from streamlit.testing.v1 import AppTest
os.environ["APP_LABEL"], os.environ["APP_REPO"] = "DEV", os.path.expanduser("~/elite-fpl")
at = AppTest.from_file(os.path.expanduser("~/elite-fpl-apps/labelled_app.py"), default_timeout=120).run()
print("DEV app exceptions:", [e.value[:200] for e in at.exception] or "none", "| tabs:", len(at.tabs), "| buttons:", [(b.label, "disabled" if b.disabled else "enabled") for b in at.button], "| info:", [i.value[:60] for i in at.info])
