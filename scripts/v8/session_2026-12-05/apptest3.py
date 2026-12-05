import os
from streamlit.testing.v1 import AppTest
os.environ["APP_LABEL"], os.environ["APP_REPO"] = "STAGING", os.path.expanduser("~/elite-fpl-staging-2")
at = AppTest.from_file(os.path.expanduser("~/elite-fpl-apps/labelled_app.py"), default_timeout=120).run()
print("exceptions:", [e.value[:200] for e in at.exception] or "none")
print("info boxes:", [i.value[:170] for i in at.info])
print("buttons:", [(b.label, "disabled" if b.disabled else "enabled") for b in at.button])
