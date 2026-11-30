import subprocess, tempfile

def render_pdf(draft) -> str:
    out = tempfile.mktemp(suffix=".pdf")
    subprocess.run(["wkhtmltopdf", "-", out], input=str(draft).encode(), check=True)
    return out
