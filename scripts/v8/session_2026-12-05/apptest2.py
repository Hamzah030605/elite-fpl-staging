import os, sys
from streamlit.testing.v1 import AppTest
os.environ["APP_LABEL"], os.environ["APP_REPO"] = "STAGING", os.path.expanduser("~/elite-fpl-staging-2")
at = AppTest.from_file(os.path.expanduser("~/elite-fpl-apps/labelled_app.py"), default_timeout=120).run()
print("exceptions:", [e.value[:300] for e in at.exception] or "none", "| errors:", [e.value[:200] for e in at.error] or "none")
print("tabs:", [t.label for t in at.tabs])
sub=[s.value for s in at.subheader]; print("subheaders (last 8):", sub[-8:])
print("warnings:", [w.value[:140] for w in at.warning][:4])
btn=[b.label for b in at.button]; print("buttons:", btn)
