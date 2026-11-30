"""Tests for skills/engineering/twelve-factor-app/scripts/audit_12factor.py.

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import textwrap
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "engineering",
                      "twelve-factor-app", "scripts", "audit_12factor.py")
spec = importlib.util.spec_from_file_location("audit_12factor", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

SECRET = "s3cr3tValue-9f8e7d"
# Assembled at runtime so this test file does not itself contain a key-shaped literal.
FAKE_AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
KEY_HEADER = "-----BEGIN RSA " + "PRIVATE KEY-----"
STICKY = "ip_" + "hash"
DAEMON_FLAG = "--" + "daemon"


class AuditTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, body):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path) or self.root, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(textwrap.dedent(body))

    def git_add_all(self):
        subprocess.run(["git", "init", "-q", self.root], check=True)
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True)

    def run_audit(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = audit.main(["--root", self.root, "--json", *args])
        return code, json.loads(out.getvalue()), out.getvalue()

    def rules(self, result):
        return sorted({f["rule"] for f in result["findings"]})

    def legacy_app(self):
        self.write("package.json", '{"scripts": {"start": "npm install && node server.js"}}\n')
        self.write("server.js", f"""\
            const password = "{SECRET}";
            const db = "postgres://admin:{SECRET}@db.internal:5432/app";
            const cache = "redis://localhost:6379";
            if (process.env.NODE_ENV === 'production') {{ enableThing(); }}
            const {{ execSync }} = require("child_process");
            execSync("convert in.png out.jpg");
            const session = require("express-session");
            app.use(session({{ store: new session.MemoryStore() }}));
            const winston = require("winston");
            winston.add(new winston.transports.File({{ filename: "app.log" }}));
            app.listen(3000);
            """)
        self.write("server.test.js", 'const url = "http://localhost:3000";\n')
        self.write("docker-compose.yml", f"services:\n  db:\n    environment:\n      POSTGRES_PASSWORD: \"{SECRET}\"\n")
        self.write("config/production.json", "{}\n")
        self.write(".env", f"API_KEY={FAKE_AWS_KEY}\n")
        self.write(".env.example", "API_KEY=\n")
        self.write("deploy.sh", "# a comment mentioning git pull is fine\nssh prod 'cd app && git pull && restart'\n")
        self.write("nginx.conf", "upstream app { %s; server a; server b; }\n" % STICKY)
        self.write("Procfile", "web: node server.js %s\n" % DAEMON_FLAG)
        self.write("Dockerfile", "FROM node:22\nRUN npm ci\nCMD npm install && node server.js\n")

    def test_flags_a_legacy_app_by_factor(self):
        self.legacy_app()
        self.git_add_all()
        code, result, raw = self.run_audit()
        self.assertEqual(code, 0)  # reports only, unless --fail-on
        self.assertEqual(self.rules(result), [
            "II-no-lockfile", "II-shell-out", "III-aws-key", "III-credential-url", "III-env-branching",
            "III-env-file-committed", "III-env-named-config", "III-secret-literal", "IV-hardcoded-host",
            "IX-no-signal-handling", "V-git-pull-deploy", "V-install-at-start", "VI-local-session-store",
            "VI-sticky-session", "VII-hardcoded-port", "VIII-daemonize", "XI-log-file",
        ])
        files = {(f["rule"], f["file"]) for f in result["findings"]}
        self.assertIn(("V-install-at-start", "Dockerfile"), files)
        self.assertIn(("V-install-at-start", "package.json"), files)
        self.assertNotIn(("IV-hardcoded-host", "server.test.js"), files)          # tests are skipped
        self.assertFalse(any(f["file"] == "docker-compose.yml" for f in result["findings"]))  # local dev creds
        self.assertFalse(any(f["file"] == ".env.example" for f in result["findings"]))
        self.assertEqual(sum(1 for f in result["findings"] if f["rule"] == "V-git-pull-deploy"), 1)
        self.assertNotIn(SECRET, raw)      # secret values are never printed
        self.assertNotIn(FAKE_AWS_KEY, raw)

    def test_migrations_in_start_command(self):
        self.write("Dockerfile", """\
            FROM python:3.12-slim
            RUN python manage.py collectstatic
            CMD sh -c "python manage.py migrate && gunicorn app:app"
            """)
        self.write("Procfile", "release: python manage.py migrate\nweb: rails db:migrate && rails server\n")
        self.write("deploy/entrypoint.sh", "#!/bin/sh\n# alembic upgrade head is run by the release job\nexec gunicorn app:app\n")
        self.git_add_all()
        _, result, _ = self.run_audit()
        hits = sorted((f["file"], f["line"]) for f in result["findings"] if f["rule"] == "V-migrate-at-start")
        self.assertEqual(hits, [("Dockerfile", 3), ("Procfile", 2)])   # release phase and comments are fine

    def test_compliant_app_is_clean(self):
        self.write("package.json", '{"scripts": {"start": "node server.js"}}\n')
        self.write("package-lock.json", "{}\n")
        self.write("server.js", """\
            const port = Number(process.env.PORT);
            const server = app.listen(port);
            process.on("SIGTERM", () => server.close(() => process.exit(0)));
            console.log(JSON.stringify({ level: "info", msg: "started" }));
            """)
        self.write("Procfile", "web: node server.js\nworker: node worker.js\n")
        self.write(".env.example", "PORT=\nDATABASE_URL=\n")
        self.git_add_all()
        code, result, _ = self.run_audit("--fail-on", "check")
        self.assertEqual((code, result["findings"]), (0, []))

    def test_sqlite_parity_uses_manifests_and_settings_only(self):
        self.write("requirements.txt", "psycopg==3.2.0\n")
        self.write("tools/lint.py", 'RULES = ["sqlite is mentioned here only as text"]\n')
        self.git_add_all()
        self.assertNotIn("X-sqlite-with-server-db", self.rules(self.run_audit()[1]))
        self.write("app/settings.py", 'DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3"}}\n')
        self.git_add_all()
        self.assertIn("X-sqlite-with-server-db", self.rules(self.run_audit()[1]))

    def test_not_in_version_control(self):
        self.write("requirements.txt", "flask==3.0.0\n")
        self.write(".env", "API_KEY=\n")
        _, result, _ = self.run_audit()
        levels = {f["rule"]: f["severity"] for f in result["findings"]}
        # Without git the script cannot know what is committed, so both are checks, not violations.
        self.assertEqual(levels["I-no-vcs"], "check")
        self.assertEqual(levels["III-env-file-committed"], "check")

    def test_other_vcs_is_recognized(self):
        self.write("requirements.txt", "flask==3.0.0\n")
        os.makedirs(os.path.join(self.root, ".svn"))
        _, result, _ = self.run_audit()
        self.assertNotIn("I-no-vcs", self.rules(result))

    def test_no_default_skip_scans_build_dirs(self):
        self.write("requirements.txt", "flask==3.0.0\n")
        self.write("build/app/server.py", f'password = "{SECRET}"\n')
        self.git_add_all()
        self.assertNotIn("III-secret-literal", self.rules(self.run_audit()[1]))
        self.assertIn("III-secret-literal", self.rules(self.run_audit("--no-default-skip")[1]))

    def test_fail_on_and_baseline(self):
        self.legacy_app()
        self.git_add_all()
        self.assertEqual(self.run_audit("--fail-on", "violation")[0], 1)

        baseline = os.path.join(self.root, "..", os.path.basename(self.root) + "-baseline.json")
        self.addCleanup(lambda: os.path.exists(baseline) and os.remove(baseline))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main(["--root", self.root, "--write-baseline", baseline]), 0)
        with open(baseline, encoding="utf-8") as handle:
            self.assertNotIn(SECRET, handle.read())  # fingerprints only

        # Known findings, shifted down a line, are tolerated.
        with open(os.path.join(self.root, "server.js"), encoding="utf-8") as handle:
            body = handle.read()
        self.write("server.js", "\n" + body)
        code, result, _ = self.run_audit("--baseline", baseline, "--fail-on", "violation")
        self.assertEqual((code, result["findings"]), (0, []))

        # A new violation fails; a removed one is counted as fixed.
        self.write("server.js", "\n" + body.replace("app.listen(3000);", "app.listen(Number(process.env.PORT));")
                   + 'const token = "%s";\n' % KEY_HEADER)
        code, result, _ = self.run_audit("--baseline", baseline, "--fail-on", "violation")
        self.assertEqual(code, 1)
        self.assertEqual(self.rules(result), ["III-private-key"])
        self.assertEqual(result["fixed_since_baseline"], 1)

    def test_skips_installed_agent_skills(self):
        self.write(".claude/skills/some-skill/scripts/tool.py", f'password = "{SECRET}"\n')
        self.write("requirements.txt", "flask==3.0.0\n")
        self.git_add_all()
        _, result, _ = self.run_audit()
        self.assertNotIn("III-secret-literal", self.rules(result))


if __name__ == "__main__":
    unittest.main()
