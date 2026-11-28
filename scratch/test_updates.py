import os, subprocess, pypdf, re

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE_DIR = r"D:\NotebookLM lite\JOB"

def test_file(html_filename):
    path = os.path.join(BASE_DIR, "tailored-resumes", html_filename)
    if not os.path.exists(path):
        path = os.path.join(BASE_DIR, html_filename)
    
    with open(path, "r", encoding="utf-8") as f:
        c = f.read()

    # 1. Update contact info
    if "rajatsharma.runs-on.dev" not in c:
        c = re.sub(
            r'(<a href="https://github\.com/RajatSharma404">github\.com/RajatSharma404</a>)',
            r'\1 &bull; \n    <a href="https://rajatsharma.runs-on.dev/" target="_blank">rajatsharma.runs-on.dev</a>',
            c
        )
        c = re.sub(
            r'(<a href="https://github\.com/RajatSharma404">github\.com/RajatSharma404</a>\s*</div>)',
            r'<a href="https://github.com/RajatSharma404">github.com/RajatSharma404</a> <span class="sep">•</span> \n      <a href="https://rajatsharma.runs-on.dev/" target="_blank">rajatsharma.runs-on.dev</a>\n    </div>',
            c
        )

    # 2. Update Ghost AI url
    if "ghost-ai-rosy-nine.vercel.app" not in c:
        # In tailored resumes:
        c = re.sub(
            r'(<div class="italic"[^>]*>Next\.js[^<]*EC2, S3\))(</div>)',
            r'\1 &bull; <a href="https://ghost-ai-rosy-nine.vercel.app/" target="_blank" style="text-decoration: underline; color: inherit;">ghost-ai-rosy-nine.vercel.app</a>\2',
            c
        )
        # In master resume:
        c = re.sub(
            r'(<span class="bold">Ghost AI: Cloud Architecture Canvas & IaC Generator</span> \| <span class="italic">Next\.js[^<]*EC2, S3\)</span>)',
            r'<span class="bold">Ghost AI: Cloud Architecture Canvas & IaC Generator</span> | <a href="https://ghost-ai-rosy-nine.vercel.app/" target="_blank" style="text-decoration: underline; color: inherit;">ghost-ai-rosy-nine.vercel.app</a>',
            c
        )

    # 3. Update Education with 10th and 12th
    if "62.8%" not in c:
        # tailored resumes:
        c = re.sub(
            r'(<div class="item-row" style="margin-bottom: 1px;">\s*<span class="italic">Bachelor of Technology in Computer Science & Engineering \| CGPA: 7\.2 / 10\.0</span>\s*<span>Kanpur, India</span>\s*</div>)',
            r'\1\n<div class="item-row" style="font-size: 9.2pt; margin-bottom: 1px;">\n  <span><span class="bold">Class XII:</span> 62.8% &bull; <span class="bold">Class X:</span> 52.6%</span>\n  <span class="italic">Kanpur, India</span>\n</div>',
            c
        )
        # master resume:
        c = re.sub(
            r'(<li><span class="bold">Academic Focus:</span>)',
            r'<li><span class="bold">Academic Background:</span> Class XII (Senior Secondary): 62.8% | Class X (Secondary): 52.6%</li>\n        \1',
            c
        )

    test_html = os.path.join(BASE_DIR, "test_out.html")
    test_pdf = os.path.join(BASE_DIR, "test_out.pdf")
    with open(test_html, "w", encoding="utf-8") as f:
        f.write(c)

    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={test_pdf}", test_html]
    subprocess.run(cmd, capture_output=True)

    pages = len(pypdf.PdfReader(test_pdf).pages)
    if os.path.exists(test_html): os.remove(test_html)
    if os.path.exists(test_pdf): os.remove(test_pdf)
    return pages

# Test on 5 sample files
samples = [
    "Rajat_Sharma_Resume.html",
    "Rajat_Sharma_FullStack_Developer.html",
    "Rajat_Sharma_Backend_API_Engineer.html",
    "Rajat_Sharma_Frontend_UI_Engineer.html",
    "Rajat_Sharma_GET_SDE_Fresher_2027.html"
]

for s in samples:
    p = test_file(s)
    print(f"{s}: {p} pages")
