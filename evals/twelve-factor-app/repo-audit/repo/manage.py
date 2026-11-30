import sys
from invoicer.db import migrate
if sys.argv[1:] == ["migrate"]:
    migrate()
