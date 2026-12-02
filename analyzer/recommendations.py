"""Actionable resume improvements, keyword optimization, and project recommendations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from analyzer.ats_scorer import ATSScoreResult
from analyzer.job_matcher import JobMatchResult
from analyzer.text_preprocessing import PreprocessedResume

# Catalog of portfolio project blueprints mapped to skills they demonstrate
PROJECT_BLUEPRINTS: list[dict[str, Any]] = [
    {
        "title": "Containerized REST API with Automated CI/CD",
        "difficulty": "Intermediate",
        "skills": ["Docker", "REST APIs", "CI/CD", "GitHub Actions", "Pytest", "Flask", "FastAPI", "Python", "PostgreSQL"],
        "description": (
            "Build a production-ready REST API with PostgreSQL persistence, automated pytest unit/integration tests, "
            "multi-stage Dockerfile, and a GitHub Actions pipeline that lints, tests, and builds on every push."
        ),
        "resume_bullet_tip": "Highlight endpoint latency, test coverage %, and zero-manual-step CI/CD deployment.",
    },
    {
        "title": "Local NLP Document Classifier & Semantic Search Engine",
        "difficulty": "Intermediate",
        "skills": ["Python", "Natural Language Processing", "spaCy", "Scikit-learn", "FastAPI", "Transformers", "Hugging Face", "RAG", "Vector Databases"],
        "description": (
            "Create a local document indexing and semantic search web service using spaCy preprocessing, "
            "TF-IDF or sentence embeddings, cosine ranking, and an evaluation benchmark tracking precision@k."
        ),
        "resume_bullet_tip": "Quantify corpus size, retrieval accuracy, and median query latency in milliseconds.",
    },
    {
        "title": "End-to-End ML Training & Evaluation Pipeline",
        "difficulty": "Advanced",
        "skills": ["Python", "Scikit-learn", "PyTorch", "TensorFlow", "Feature Engineering", "Model Evaluation", "Pandas", "NumPy", "MLOps", "MLflow", "Docker"],
        "description": (
            "Design a reproducible ML pipeline with automated feature engineering, cross-validation, "
            "experiment tracking (MLflow), model serialization, and a containerized inference endpoint."
        ),
        "resume_bullet_tip": "Report baseline vs. tuned F1/RMSE improvements and automated validation checks.",
    },
    {
        "title": "Interactive Business KPI & Cohort Analytics Dashboard",
        "difficulty": "Beginner–Intermediate",
        "skills": ["SQL", "Pandas", "Data Visualization", "Power BI", "Tableau", "Excel", "Statistics", "Data Cleaning", "Reporting", "A/B Testing"],
        "description": (
            "Clean a multi-table transactional dataset with SQL and Pandas, compute retention cohorts and A/B test "
            "significance, and publish an interactive executive KPI dashboard with drill-down filters."
        ),
        "resume_bullet_tip": "State dataset size, SQL query optimization gains, and concrete business insights uncovered.",
    },
    {
        "title": "Kubernetes Microservices Observability Stack",
        "difficulty": "Advanced",
        "skills": ["Kubernetes", "Docker", "Terraform", "AWS", "Linux", "Monitoring", "Prometheus", "Grafana", "Bash", "CI/CD", "Networking"],
        "description": (
            "Provision cloud infrastructure using Terraform, deploy multi-service containers on Kubernetes, "
            "and instrument Prometheus + Grafana dashboards with automated alerting rules."
        ),
        "resume_bullet_tip": "Mention IaC repeatability, deployment rollback speed, and SLA/uptime metrics monitored.",
    },
    {
        "title": "Full-Stack Task & Analytics Workspace",
        "difficulty": "Intermediate",
        "skills": ["JavaScript", "TypeScript", "React", "Next.js", "HTML5", "CSS3", "Node.js", "Express.js", "PostgreSQL", "MongoDB", "Tailwind CSS", "Responsive Design"],
        "description": (
            "Develop a responsive full-stack web app with TypeScript + React frontend, JWT-authenticated REST API, "
            "relational/document database modeling, and Lighthouse accessibility/performance optimization."
        ),
        "resume_bullet_tip": "Cite Lighthouse performance/accessibility scores and API response time improvements.",
    },
    {
        "title": "Enterprise Spring Boot Order & Inventory Microservice",
        "difficulty": "Intermediate",
        "skills": ["Java", "Spring Boot", "Spring", "Hibernate", "SQL", "PostgreSQL", "MySQL", "Maven", "JUnit", "Microservices", "Kafka", "Docker"],
        "description": (
            "Implement a Java Spring Boot microservice with JPA/Hibernate persistence, JUnit 5 integration tests, "
            "event-driven updates, and Docker Compose orchestration."
        ),
        "resume_bullet_tip": "Include throughput benchmarks, transaction safety details, and unit test coverage.",
    },
    {
        "title": "Accessible Design-System & Web Performance Portfolio",
        "difficulty": "Beginner–Intermediate",
        "skills": ["HTML5", "CSS3", "JavaScript", "TypeScript", "React", "Accessibility", "Web Performance", "Responsive Design", "Vite", "SEO"],
        "description": (
            "Build a component library and multi-page web application adhering to WCAG AA contrast, keyboard navigation, "
            "semantic landmarks, bundle splitting, and Core Web Vitals optimization."
        ),
        "resume_bullet_tip": "Document Core Web Vitals (LCP/CLS) improvements and WCAG compliance checks.",
    },
    {
        "title": "Algorithmic Benchmark & Concurrent Cache Service",
        "difficulty": "Intermediate",
        "skills": ["C++", "Java", "Python", "Go", "Data Structures", "Algorithms", "System Design", "Multithreading", "Unit Testing", "Linux"],
        "description": (
            "Engineer a thread-safe LRU/LFU in-memory cache and request rate limiter with comprehensive unit tests, "
            "complexity benchmarks, and profiling documentation."
        ),
        "resume_bullet_tip": "Quantify ops/sec throughput under concurrency and memory footprint trade-offs.",
    },
]


@dataclass
class RecommendationBundle:
    """Structured recommendations across improvements, keywords, and projects."""

    improvement_recommendations: list[dict[str, str]] = field(default_factory=list)
    keyword_suggestions: list[dict[str, str]] = field(default_factory=list)
    project_recommendations: list[dict[str, Any]] = field(default_factory=list)


def generate_recommendations(
    preprocessed: PreprocessedResume,
    job_match: JobMatchResult,
    ats_result: ATSScoreResult,
) -> RecommendationBundle:
    """Create tailored, prioritized recommendations grounded in actual analysis findings."""
    improvements: list[dict[str, str]] = []
    quality = ats_result.quality_report
    summary_eval = ats_result.summary_evaluation

    # 1. Missing critical sections & contact info
    if quality:
        if not quality.contact_completeness.get("has_email") or not quality.contact_completeness.get("has_phone"):
            improvements.append({
                "priority": "High",
                "category": "Contact Info",
                "title": "Ensure Complete Contact Details",
                "detail": "Add both a professional email address and reachable phone number in plain text at the top (avoid embedding contact info inside images or PDF headers that parsers skip).",
            })
        if not quality.contact_completeness.get("has_profile_link"):
            improvements.append({
                "priority": "Medium",
                "category": "Profile Links",
                "title": "Include GitHub / LinkedIn / Portfolio Links",
                "detail": f"For {job_match.target_role_title} roles, linking an active GitHub or portfolio strengthens technical credibility.",
            })
        if not quality.experience_detected:
            improvements.append({
                "priority": "High",
                "category": "Structure",
                "title": "Add a Clearly Labeled Experience Section",
                "detail": "Use a standard heading like 'Work Experience' or 'Experience' (or 'Internships' for students) with role titles, dates, and bulleted accomplishments.",
            })
        if not quality.education_detected:
            improvements.append({
                "priority": "High",
                "category": "Structure",
                "title": "Include an Education Section",
                "detail": "Add a standard 'Education' heading listing your degree, institution, and graduation year or relevant coursework.",
            })
        if not quality.skills_section_detected:
            improvements.append({
                "priority": "Medium",
                "category": "Structure",
                "title": "Create a Dedicated Technical Skills Section",
                "detail": "Group your tools into scannable categories (Languages, Frameworks, Databases, Cloud/DevOps) so both recruiters and ATS parsers spot them immediately.",
            })
        if not quality.projects_detected:
            improvements.append({
                "priority": "Medium",
                "category": "Projects",
                "title": "Add a Projects Section Demonstrating Applied Skills",
                "detail": "List 2–3 substantial projects with tech stack tags, architectural choices, and measurable outcomes.",
            })

        # 2. Quantified impact & action verbs
        if quality.quantified_metrics_count < 3:
            improvements.append({
                "priority": "High",
                "category": "Impact & Metrics",
                "title": "Quantify Your Achievements with Numbers",
                "detail": (
                    f"Only {quality.quantified_metrics_count} quantified metric(s) were detected. "
                    "Rewrite bullets using the XYZ formula (Accomplished X, measured by Y, by doing Z) — e.g., latency reduced by 35%, accuracy improved to 92%, or 10k+ daily requests served."
                ),
            })
        if quality.action_verbs_count < 5:
            improvements.append({
                "priority": "Medium",
                "category": "Writing Style",
                "title": "Start Bullets with Strong Action Verbs",
                "detail": "Begin experience and project bullets with crisp engineering verbs like Architected, Automated, Built, Deployed, Optimized, or Validated instead of passive phrasing.",
            })
        if quality.bullet_count < 4:
            improvements.append({
                "priority": "Medium",
                "category": "Readability",
                "title": "Use Concise Bullet Points Instead of Dense Paragraphs",
                "detail": "Break long narrative paragraphs into 1–2 line bullet points to improve recruiter 6-second scannability.",
            })
        if quality.word_count < 220:
            improvements.append({
                "priority": "High",
                "category": "Content Depth",
                "title": "Expand Technical Depth & Responsibilities",
                "detail": f"Your resume has {quality.word_count} words. Aim for 350–750 words detailing tools used, architecture, testing, and outcomes.",
            })
        elif quality.word_count > 1050:
            improvements.append({
                "priority": "Low",
                "category": "Conciseness",
                "title": "Trim Older or Redundant Details",
                "detail": f"At {quality.word_count} words, tightening repetitive bullets can sharpen focus on your strongest {job_match.target_role_title} evidence.",
            })

    # 3. Professional Summary feedback
    if summary_eval and not summary_eval.present:
        improvements.append({
            "priority": "High",
            "category": "Professional Summary",
            "title": "Add a Tailored Professional Summary",
            "detail": f"Include a 3–4 sentence summary targeting '{job_match.target_role_title}' with your core stack and top measurable impact.",
        })
    elif summary_eval and summary_eval.status == "needs_work":
        improvements.append({
            "priority": "Medium",
            "category": "Professional Summary",
            "title": "Strengthen Your Professional Summary",
            "detail": " ".join(summary_eval.feedback),
        })

    # 4. Core skills gap
    if job_match.missing_core_skills:
        top_missing = ", ".join(job_match.missing_core_skills[:5])
        improvements.append({
            "priority": "High",
            "category": "Skills Alignment",
            "title": f"Bridge Core Skill Gaps for {job_match.target_role_title}",
            "detail": (
                f"Priority missing core skills: {top_missing}. Only add skills you genuinely know—build a small "
                "project or coursework artifact with them first, then showcase both the skill and evidence."
            ),
        })

    # Sort improvements by priority
    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    improvements.sort(key=lambda item: priority_rank.get(item["priority"], 3))

    # 5. Keyword optimization suggestions
    keyword_suggestions: list[dict[str, str]] = []
    for skill in job_match.missing_core_skills[:6]:
        keyword_suggestions.append({
            "keyword": skill,
            "type": "Core Skill",
            "placement": "Technical Skills & Experience/Project bullets",
            "suggestion": f"If you have hands-on experience with {skill}, name it explicitly in your Skills section and describe how you used it in a bullet point.",
        })
    for kw in job_match.missing_keywords[:5]:
        if all(kw.lower() != item["keyword"].lower() for item in keyword_suggestions):
            keyword_suggestions.append({
                "keyword": kw,
                "type": "Role / JD Phrase",
                "placement": "Professional Summary or Experience bullets",
                "suggestion": f"Naturally weave '{kw}' into relevant achievement bullets rather than stuffing keywords.",
            })
    for skill in job_match.missing_secondary_skills[:3]:
        if len(keyword_suggestions) < 10:
            keyword_suggestions.append({
                "keyword": skill,
                "type": "Ecosystem Skill",
                "placement": "Technical Skills or Projects",
                "suggestion": f"Consider gaining and highlighting {skill} to stand out for {job_match.target_role_title} listings.",
            })

    # 6. Project recommendations driven by missing skills
    missing_pool = set(job_match.missing_core_skills + job_match.missing_secondary_skills)
    scored_projects: list[tuple[int, int, dict[str, Any], list[str]]] = []

    for blueprint in PROJECT_BLUEPRINTS:
        bp_skills = blueprint["skills"]
        covered_missing = [s for s in bp_skills if s in missing_pool]
        # Secondary score: how many core missing skills it covers
        core_hits = sum(1 for s in covered_missing if s in job_match.missing_core_skills)
        if covered_missing:
            scored_projects.append((core_hits, len(covered_missing), blueprint, covered_missing))

    scored_projects.sort(key=lambda x: (-x[0], -x[1], x[2]["title"]))

    project_recommendations: list[dict[str, Any]] = []
    for _core_hits, _total_hits, bp, covered in scored_projects[:4]:
        project_recommendations.append({
            "title": bp["title"],
            "difficulty": bp["difficulty"],
            "addresses_missing_skills": covered,
            "all_project_skills": bp["skills"],
            "description": bp["description"],
            "resume_bullet_tip": bp["resume_bullet_tip"],
        })

    # If the candidate already has nearly all target skills, still recommend 2 advanced portfolio sharpeners
    if not project_recommendations:
        for bp in PROJECT_BLUEPRINTS[:2]:
            project_recommendations.append({
                "title": bp["title"],
                "difficulty": bp["difficulty"],
                "addresses_missing_skills": [],
                "all_project_skills": bp["skills"],
                "description": bp["description"],
                "resume_bullet_tip": bp["resume_bullet_tip"],
            })

    return RecommendationBundle(
        improvement_recommendations=improvements,
        keyword_suggestions=keyword_suggestions,
        project_recommendations=project_recommendations,
    )
