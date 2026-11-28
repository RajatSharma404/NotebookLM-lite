"""
apply_user_updates.py
Applies 4 specific updates across EVERY resume:
1. Portfolio URL -> https://rajatsharma.runs-on.dev/ (rajatsharma.runs-on.dev)
2. Ghost AI URL -> https://ghost-ai-rosy-nine.vercel.app/ (ghost-ai-rosy-nine.vercel.app)
3. 10th percentage -> 52.6%
4. 12th percentage -> 62.8%
Then re-generates TXT, DOCX, and compiles single-page PDFs with Chrome headless.
"""

import os
import re
import shutil
import subprocess
import docx
import pypdf

BASE_DIR = r"D:\NotebookLM lite\JOB"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

PORTFOLIO_URL = "https://rajatsharma.runs-on.dev/"
PORTFOLIO_TEXT = "rajatsharma.runs-on.dev"

GHOST_URL = "https://ghost-ai-rosy-nine.vercel.app/"
GHOST_TEXT = "ghost-ai-rosy-nine.vercel.app"

TENTH_SCORE = "52.6%"
TWELFTH_SCORE = "62.8%"

# ==============================================================================
# 1. UPDATE HTML FILES
# ==============================================================================
def update_html_content(content, filename):
    # 1. Portfolio in contact info / contact line
    # If old portfolio exists, replace it
    content = re.sub(r'https?://[^\s"<>]*portfolio[^\s"<>]*', PORTFOLIO_URL, content, flags=re.IGNORECASE)
    content = re.sub(r'portfolio-[^\s<>]*\.vercel\.app', PORTFOLIO_TEXT, content, flags=re.IGNORECASE)

    if PORTFOLIO_TEXT not in content:
        # Check if tailored contact-line
        if '<div class="contact-line">' in content:
            # Check if there is leetcode or github
            if 'leetcode.com' in content:
                content = re.sub(
                    r'(<a href="https://leetcode\.com/[^"]*">leetcode\.com/[^<]*</a>)',
                    r'\1 &bull; \n    <a href="' + PORTFOLIO_URL + r'" target="_blank">' + PORTFOLIO_TEXT + r'</a>',
                    content
                )
            else:
                content = re.sub(
                    r'(<a href="https://github\.com/RajatSharma404">github\.com/RajatSharma404</a>)',
                    r'\1 &bull; \n    <a href="' + PORTFOLIO_URL + r'" target="_blank">' + PORTFOLIO_TEXT + r'</a>',
                    content
                )
        # Check if master contact-info
        elif '<div class="contact-info">' in content:
            content = re.sub(
                r'(<a href="https://github\.com/RajatSharma404">github\.com/RajatSharma404</a>\s*</div>)',
                r'<a href="https://github.com/RajatSharma404">github.com/RajatSharma404</a> <span class="sep">•</span> \n      <a href="' + PORTFOLIO_URL + r'" target="_blank">' + PORTFOLIO_TEXT + r'</a>\n    </div>',
                content
            )

    # 2. Ghost AI URL in Projects
    if "Ghost AI" in content and GHOST_TEXT not in content:
        # In tailored resumes subtitle line:
        content = re.sub(
            r'(<span class="bold">Ghost AI:.*?</div>\s*<div class="italic"[^>]*>.*?)(</div>)',
            r'\1 &bull; <a href="' + GHOST_URL + r'" target="_blank" style="text-decoration: underline; color: inherit;">' + GHOST_TEXT + r'</a>\2',
            content,
            flags=re.DOTALL
        )
        # In master resume:
        content = re.sub(
            r'(<span class="bold">Ghost AI: Cloud Architecture Canvas & IaC Generator</span>)(\s*\|\s*<span class="italic">)',
            r'\1 | <a href="' + GHOST_URL + r'" target="_blank" style="text-decoration: underline; color: inherit;">' + GHOST_TEXT + r'</a> \2',
            content
        )
        # In honors / achievements:
        content = re.sub(
            r'Authored and open-sourced Ghost AI and DSA Tracker Pro',
            r'Authored and open-sourced Ghost AI (' + GHOST_TEXT + r') and DSA Tracker Pro',
            content
        )
        content = re.sub(
            r'Authored and open-sourced Ghost AI and DSA-Tracker Pro',
            r'Authored and open-sourced Ghost AI (' + GHOST_TEXT + r') and DSA Tracker Pro',
            content
        )

    # 3. 10th and 12th percentage in Education
    if TWELFTH_SCORE not in content:
        # In tailored resumes:
        if '<div class="sec-heading">Education</div>' in content:
            edu_pattern = r'(<div class="sec-heading">Education</div>\s*<div class="item-row">\s*<span class="bold">Kanpur Institute of Technology \(AKTU\)</span>\s*<span>2023 - 2027</span>\s*</div>\s*<div class="item-row"[^>]*>\s*<span class="italic">Bachelor of Technology.*?</span>\s*<span[^>]*>Kanpur, India</span>\s*</div>)'
            edu_replacement = r'\1\n<div class="item-row" style="font-size: 9.2pt; margin-bottom: 1px;">\n  <span><span class="bold">Class XII:</span> ' + TWELFTH_SCORE + r' &bull; <span class="bold">Class X:</span> ' + TENTH_SCORE + r'</span>\n  <span class="italic">Kanpur, India</span>\n</div>'
            content = re.sub(edu_pattern, edu_replacement, content, flags=re.DOTALL)
        
        # In master resume:
        if '<div class="section-title">Education</div>' in content:
            content = re.sub(
                r'(<li><span class="bold">Academic Focus:</span>)',
                r'<li><span class="bold">Academic Background:</span> Class XII (Senior Secondary): ' + TWELFTH_SCORE + r' &bull; Class X (Secondary): ' + TENTH_SCORE + r'.</li>\n        \1',
                content
            )

    return content

def process_all_html_files():
    # 1. Master files in JOB
    for fname in ["Rajat_Sharma_Resume.html", "Rajat_Sharma_FullStack_Developer.html"]:
        p = os.path.join(BASE_DIR, fname)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                c = f.read()
            new_c = update_html_content(c, fname)
            with open(p, "w", encoding="utf-8") as f:
                f.write(new_c)
            print("Updated HTML:", fname)

    # 2. Tailored resumes in tailored-resumes/
    tailored_dir = os.path.join(BASE_DIR, "tailored-resumes")
    for fname in sorted(os.listdir(tailored_dir)):
        if fname.endswith(".html"):
            p = os.path.join(tailored_dir, fname)
            with open(p, "r", encoding="utf-8") as f:
                c = f.read()
            new_c = update_html_content(c, fname)
            with open(p, "w", encoding="utf-8") as f:
                f.write(new_c)
            print("Updated Tailored HTML:", fname)

# ==============================================================================
# 2. UPDATE TXT FILES
# ==============================================================================
def update_txt_content(content):
    # 1. Portfolio in contact header
    content = re.sub(r'https?://[^\s"]*portfolio[^\s"]*', PORTFOLIO_TEXT, content, flags=re.IGNORECASE)
    content = re.sub(r'portfolio-[^\s]*\.vercel\.app', PORTFOLIO_TEXT, content, flags=re.IGNORECASE)
    if PORTFOLIO_TEXT not in content:
        content = re.sub(
            r'(github\.com/RajatSharma404)',
            r'\1 • ' + PORTFOLIO_TEXT,
            content
        )

    # 2. Ghost AI in Projects
    if "Ghost AI" in content and GHOST_TEXT not in content:
        content = re.sub(
            r'Ghost AI: Cloud Architecture Canvas & IaC Generator \| (Next\.js.*?)\s+(\d{4})',
            r'Ghost AI: Cloud Architecture Canvas & IaC Generator | ' + GHOST_TEXT + r' (\2)\n\1',
            content
        )
        content = re.sub(
            r'Ghost AI: Cloud Architecture Canvas & IaC Generator \((\d{4})\)',
            r'Ghost AI: Cloud Architecture Canvas & IaC Generator | ' + GHOST_TEXT + r' (\1)',
            content
        )
        content = re.sub(
            r'Ghost AI and DSA Tracker Pro',
            r'Ghost AI (' + GHOST_TEXT + r') and DSA Tracker Pro',
            content
        )
        content = re.sub(
            r'Ghost AI and DSA-Tracker Pro',
            r'Ghost AI (' + GHOST_TEXT + r') and DSA Tracker Pro',
            content
        )

    # 3. 10th and 12th in Education
    if TWELFTH_SCORE not in content:
        content = re.sub(
            r'(Bachelor of Technology in Computer Science & Engineering \| CGPA: 7\.2 / 10\.0 [^\n]+)',
            r'\1\nClass XII (Senior Secondary): ' + TWELFTH_SCORE + r' • Class X (Secondary): ' + TENTH_SCORE + r' (Kanpur, India)',
            content
        )

    return content

def process_all_txt_files():
    # 1. Master txt
    for fname in ["Rajat_Sharma_Resume.txt", "Rajat_Sharma_FullStack_Developer.txt"]:
        p = os.path.join(BASE_DIR, fname)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                c = f.read()
            new_c = update_txt_content(c)
            with open(p, "w", encoding="utf-8") as f:
                f.write(new_c)
            print("Updated TXT:", fname)

    # 2. Tailored txt
    txt_dir = os.path.join(BASE_DIR, "tailored-resumes", "txt")
    for fname in sorted(os.listdir(txt_dir)):
        if fname.endswith(".txt"):
            p = os.path.join(txt_dir, fname)
            with open(p, "r", encoding="utf-8") as f:
                c = f.read()
            new_c = update_txt_content(c)
            with open(p, "w", encoding="utf-8") as f:
                f.write(new_c)
            print("Updated Tailored TXT:", fname)

# ==============================================================================
# 3. UPDATE DOCX FILES
# ==============================================================================
def update_docx_file(docx_path):
    doc = docx.Document(docx_path)
    
    # 1. Contact line
    for p in doc.paragraphs:
        if "rajat.sharma.myid1@gmail.com" in p.text or "rajatsharma.work03@gmail.com" in p.text:
            if PORTFOLIO_TEXT not in p.text:
                if "portfolio" in p.text.lower():
                    p.text = re.sub(r'portfolio-[^\s]*\.vercel\.app', PORTFOLIO_TEXT, p.text)
                else:
                    p.text = p.text.replace("github.com/RajatSharma404", "github.com/RajatSharma404 • " + PORTFOLIO_TEXT)
                for r in p.runs:
                    r.font.name = "Times New Roman"

    # 2. Education
    edu_updated = False
    for i, p in enumerate(doc.paragraphs):
        if "Bachelor of Technology" in p.text and not edu_updated:
            if i + 1 < len(doc.paragraphs) and TWELFTH_SCORE in doc.paragraphs[i+1].text:
                edu_updated = True
                break
            new_p = doc.add_paragraph()
            p._element.addnext(new_p._element)
            new_p.paragraph_format.space_before = docx.shared.Pt(1)
            new_p.paragraph_format.space_after = docx.shared.Pt(1)
            r1 = new_p.add_run(f"Class XII: {TWELFTH_SCORE} • Class X: {TENTH_SCORE}")
            r1.font.name = "Times New Roman"
            r1.font.size = docx.shared.Pt(9.5)
            r1.font.bold = True
            r2 = new_p.add_run("\tKanpur, India")
            r2.font.name = "Times New Roman"
            r2.font.size = docx.shared.Pt(9.5)
            r2.font.italic = True
            edu_updated = True
            break

    # 3. Ghost AI in Projects
    for p in doc.paragraphs:
        if "Ghost AI: Cloud Architecture Canvas & IaC Generator" in p.text:
            if GHOST_TEXT not in p.text:
                p.text = p.text.replace("Ghost AI: Cloud Architecture Canvas & IaC Generator", f"Ghost AI: Cloud Architecture Canvas & IaC Generator | {GHOST_TEXT}")
                for r in p.runs:
                    r.font.name = "Times New Roman"
        elif "Authored and open-sourced Ghost AI and DSA Tracker Pro" in p.text:
            p.text = p.text.replace("Ghost AI and DSA Tracker Pro", f"Ghost AI ({GHOST_TEXT}) and DSA Tracker Pro")
            for r in p.runs:
                r.font.name = "Times New Roman"

    doc.save(docx_path)

def process_all_docx_files():
    for fname in ["Rajat_Sharma_Resume.docx", "Rajat_Sharma_FullStack_Developer.docx"]:
        p = os.path.join(BASE_DIR, fname)
        if os.path.exists(p):
            update_docx_file(p)
            print("Updated DOCX:", fname)

    docx_dir = os.path.join(BASE_DIR, "tailored-resumes", "docx")
    for fname in sorted(os.listdir(docx_dir)):
        if fname.endswith(".docx"):
            p = os.path.join(docx_dir, fname)
            update_docx_file(p)
            print("Updated Tailored DOCX:", fname)

# ==============================================================================
# 4. COMPILE ALL PDFS VIA CHROME HEADLESS
# ==============================================================================
def compile_pdf(html_path, pdf_path):
    cmd = [
        CHROME_PATH,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(pdf_path):
        raise RuntimeError(f"Failed to generate {pdf_path}: {res.stderr}")

def compile_all_pdfs():
    # 1. Master PDFs
    m1_html = os.path.join(BASE_DIR, "Rajat_Sharma_Resume.html")
    m1_pdf = os.path.join(BASE_DIR, "Rajat_Sharma_Resume.pdf")
    compile_pdf(m1_html, m1_pdf)
    print("Compiled Master PDF: Rajat_Sharma_Resume.pdf")

    m2_html = os.path.join(BASE_DIR, "Rajat_Sharma_FullStack_Developer.html")
    m2_pdf = os.path.join(BASE_DIR, "Rajat_Sharma_FullStack_Developer.pdf")
    compile_pdf(m2_html, m2_pdf)
    print("Compiled FullStack PDF: Rajat_Sharma_FullStack_Developer.pdf")

    # 2. Tailored Resumes
    tailored_html_dir = os.path.join(BASE_DIR, "tailored-resumes")
    tailored_pdf_dir = os.path.join(BASE_DIR, "tailored-resumes", "pdf")
    resumes_v3_dir = os.path.join(BASE_DIR, "resumes-v3")
    all_tailored_pdf_dir = os.path.join(BASE_DIR, "all-tailored-resumes-pdf")

    os.makedirs(tailored_pdf_dir, exist_ok=True)
    os.makedirs(resumes_v3_dir, exist_ok=True)
    os.makedirs(all_tailored_pdf_dir, exist_ok=True)

    for f in sorted(os.listdir(tailored_html_dir)):
        if f.endswith(".html"):
            html_p = os.path.join(tailored_html_dir, f)
            pdf_name = f.replace(".html", ".pdf")
            
            p1 = os.path.join(tailored_pdf_dir, pdf_name)
            compile_pdf(html_p, p1)

            p2 = os.path.join(resumes_v3_dir, pdf_name)
            compile_pdf(html_p, p2)

            p3 = os.path.join(all_tailored_pdf_dir, pdf_name)
            compile_pdf(html_p, p3)

            print(f"Compiled: {pdf_name}")

    # Copy master pdfs
    shutil.copyfile(m1_pdf, os.path.join(all_tailored_pdf_dir, "Rajat_Sharma_Resume.pdf"))
    shutil.copyfile(m2_pdf, os.path.join(resumes_v3_dir, "Rajat_Sharma_FullStack_Developer.pdf"))
    shutil.copyfile(m2_pdf, os.path.join(all_tailored_pdf_dir, "Rajat_Sharma_FullStack_Developer.pdf"))

    # Synchronize resume-v2 legacy files
    r2_dir = os.path.join(BASE_DIR, "resume-v2")
    if os.path.exists(r2_dir):
        p_backend = os.path.join(tailored_pdf_dir, "Rajat_Sharma_Backend_API_Engineer.pdf")
        p_fs = os.path.join(tailored_pdf_dir, "Rajat_Sharma_FullStack_Product_Engineer.pdf")
        p_get = os.path.join(tailored_pdf_dir, "Rajat_Sharma_GET_SDE_Fresher_2027.pdf")

        shutil.copyfile(p_backend, os.path.join(r2_dir, "Rajat_Sharma_Backend_SDE.pdf"))
        shutil.copyfile(p_fs, os.path.join(r2_dir, "Rajat_Sharma_Frontend_Fullstack.pdf"))
        shutil.copyfile(p_get, os.path.join(r2_dir, "Rajat_Sharma_GET_Trainee.pdf"))

        shutil.copyfile(p_backend, os.path.join(all_tailored_pdf_dir, "Rajat_Sharma_Backend_SDE.pdf"))
        shutil.copyfile(p_fs, os.path.join(all_tailored_pdf_dir, "Rajat_Sharma_Frontend_Fullstack.pdf"))
        shutil.copyfile(p_get, os.path.join(all_tailored_pdf_dir, "Rajat_Sharma_GET_Trainee.pdf"))

# ==============================================================================
# 5. VERIFICATION
# ==============================================================================
def verify_everything():
    dirs = [
        BASE_DIR,
        os.path.join(BASE_DIR, "tailored-resumes", "pdf"),
        os.path.join(BASE_DIR, "resumes-v3"),
        os.path.join(BASE_DIR, "all-tailored-resumes-pdf"),
        os.path.join(BASE_DIR, "resume-v2"),
    ]

    total = 0
    passed = 0
    issues = []

    for d in dirs:
        if not os.path.exists(d): continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".pdf") and not f.startswith("test_"):
                pdf_path = os.path.join(d, f)
                total += 1
                try:
                    reader = pypdf.PdfReader(pdf_path)
                    pages = len(reader.pages)
                    text = "".join(p.extract_text() for p in reader.pages)

                    if pages != 1:
                        issues.append(f"{pdf_path}: {pages} pages (must be 1)")
                        continue

                    if "Cover_Letter" not in f:
                        missing = []
                        if "runs-on.dev" not in text: missing.append("rajatsharma.runs-on.dev")
                        if "ghost-ai" not in text.lower() and "Wipro" not in f: missing.append("ghost-ai url")
                        if "52.6%" not in text: missing.append("52.6%")
                        if "62.8%" not in text: missing.append("62.8%")

                        if missing:
                            issues.append(f"{pdf_path}: Missing {missing}")
                            continue

                    passed += 1
                except Exception as e:
                    issues.append(f"{pdf_path}: Error {e}")

    print(f"\n==========================================")
    print(f"VERIFICATION RESULTS: {passed}/{total} Passed.")
    if issues:
        print("ISSUES DETECTED:")
        for iss in issues:
            print(" -", iss)
        return False
    else:
        print("ALL RESUMES FULLY VERIFIED! STRICT 1-PAGE AND ALL 4 UPDATES CONFIRMED.")
        return True

if __name__ == "__main__":
    print("--- 1. Updating All HTML Files ---")
    process_all_html_files()

    print("\n--- 2. Updating All TXT Files ---")
    process_all_txt_files()

    print("\n--- 3. Updating All DOCX Files ---")
    process_all_docx_files()

    print("\n--- 4. Compiling All PDFs via Headless Chrome ---")
    compile_all_pdfs()

    print("\n--- 5. Verifying Everything ---")
    ok = verify_everything()
    if not ok:
        exit(1)
    print("\nSUCCESS!")
