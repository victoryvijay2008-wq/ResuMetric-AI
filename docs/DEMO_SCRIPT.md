# ResuMetric AI — 3-Minute Portfolio Demonstration Script

1. **Start Locally & Show Zero Cloud Dependencies (`0:00–0:30`)**
   - Launch `.\.venv\Scripts\python.exe app.py` and open `http://127.0.0.1:5000`.
   - Highlight the dark-navy glassmorphism landing page, 10 built-in tech role cards, and 100% offline stack (spaCy `en_core_web_sm`, scikit-learn TF-IDF, PyMuPDF, python-docx, vendored Chart.js).

2. **Create a Private Workspace (`0:30–1:00`)**
   - Click **Get Started** (`/register`), create an account (hashed via Argon2id, CSRF-protected form, `HttpOnly`/`SameSite=Lax` cookie), and land automatically in `/analyze`.

3. **Upload & Analyze a Resume (`1:00–1:45`)**
   - Drag and drop a PDF or DOCX resume into the dropzone, choose a target role (e.g., *AI Engineer*), and optionally paste a custom job description or click **Load Sample JD for Role**.
   - Click **Run Local AI Resume Analysis** — point out that the temporary upload is validated by magic bytes and deleted from `uploads/` immediately after extraction.

4. **Inspect Transparent ATS Breakdown & Skills Gap (`1:45–2:30`)**
   - Walk through `/results/<id>`: radial Estimated ATS Score gauge, TF-IDF cosine similarity, weighted skill match, explicit ATS disclaimer, 5-criteria rubric breakdown, Professional Summary evaluation, prioritized improvement tips, keyword suggestions, and tailored portfolio project recommendations.
   - Click **Skills Gap Dashboard** (`/skills-gap/<id>`) to demonstrate the Chart.js Category Readiness Radar and Matched vs. Missing bar chart.

5. **Export Reports & History Isolation (`2:30–3:00`)**
   - Download the locally generated **PDF**, **Markdown**, and **JSON** reports (streamed in memory with zero leftover report files on disk).
   - Open **History** (`/history`) to show the score progression trend chart and explain strict per-user SQLite ownership (`WHERE id = ? AND user_id = ?`).
