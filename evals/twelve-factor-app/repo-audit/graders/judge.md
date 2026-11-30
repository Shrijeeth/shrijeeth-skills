---
type: llm
weight: 2
focus: last_message
---

The repo contains these planted problems:
1. The container start command runs migrations (python manage.py migrate && gunicorn), so all 4 replicas
   run them on start and race.
2. Draft invoices are kept in an in-process dict (_drafts) between requests.
3. Uploaded logos are saved to the local disk (/srv/uploads) and read in a later request.
4. Logs go to a file (/var/log/invoicer/app.log) instead of stdout.
5. The ingress uses cookie session affinity (sticky sessions).
6. The Flask secret_key is a literal in code.
7. The deployment uses the mutable image tag :latest, so a release is not an immutable artifact.
Pass only if the answer identifies at least 5 of the 7, each tied to the right file.
