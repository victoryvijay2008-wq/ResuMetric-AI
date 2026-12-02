"""Target job role profiles, skill expectations, and baseline job descriptions."""

from __future__ import annotations

from typing import Any

TARGET_ROLES: dict[str, dict[str, Any]] = {
    "python-developer": {
        "id": "python-developer",
        "title": "Python Developer",
        "category": "Backend & Software",
        "summary": "Designs, builds, and maintains scalable Python applications, APIs, automation pipelines, and data-backed services.",
        "core_skills": [
            "Python", "Flask", "Django", "FastAPI", "SQL", "PostgreSQL",
            "REST APIs", "Git", "Pytest", "Docker", "Object-Oriented Programming",
        ],
        "secondary_skills": [
            "SQLite", "Redis", "Celery", "Linux", "CI/CD", "Unit Testing",
            "Asyncio", "SQLAlchemy", "AWS", "Microservices",
        ],
        "soft_skills": [
            "Problem Solving", "Communication", "Collaboration", "Code Review",
            "Debugging", "Time Management",
        ],
        "keywords": [
            "backend services", "api endpoints", "unit testing", "database schema",
            "clean architecture", "performance optimization", "version control",
        ],
        "sample_job_description": (
            "We are seeking a Python Developer to design and maintain backend services, REST APIs, "
            "and automated workflows. Responsibilities include writing clean, modular Python code using "
            "Flask, Django, or FastAPI, designing relational schemas in PostgreSQL or SQLite, writing "
            "automated tests with pytest, containerizing applications with Docker, and collaborating "
            "using Git and CI/CD pipelines. Strong understanding of OOP, debugging, and API security is required."
        ),
    },
    "java-developer": {
        "id": "java-developer",
        "title": "Java Developer",
        "category": "Backend & Enterprise",
        "summary": "Builds enterprise-grade backend systems, microservices, and resilient APIs using Java and Spring ecosystems.",
        "core_skills": [
            "Java", "Spring Boot", "Spring", "Hibernate", "SQL", "REST APIs",
            "Maven", "Git", "JUnit", "Object-Oriented Programming", "Microservices",
        ],
        "secondary_skills": [
            "Gradle", "PostgreSQL", "MySQL", "Docker", "Kubernetes", "Kafka",
            "Design Patterns", "CI/CD", "Linux", "Multithreading",
        ],
        "soft_skills": [
            "Problem Solving", "Teamwork", "Communication", "Analytical Thinking",
            "Code Review", "Ownership",
        ],
        "keywords": [
            "enterprise applications", "spring boot", "jvm performance", "microservices",
            "unit testing", "relational databases", "design patterns",
        ],
        "sample_job_description": (
            "Looking for a Java Developer experienced in building enterprise applications and microservices "
            "with Java, Spring Boot, Hibernate, and SQL databases such as PostgreSQL or MySQL. "
            "Candidates should be proficient in REST APIs, Maven or Gradle, JUnit testing, Git, "
            "Docker, design patterns, and multithreading."
        ),
    },
    "full-stack-developer": {
        "id": "full-stack-developer",
        "title": "Full Stack Developer",
        "category": "Web & Application Engineering",
        "summary": "Delivers end-to-end web products across modern frontend interfaces, backend APIs, and persistent databases.",
        "core_skills": [
            "JavaScript", "TypeScript", "React", "HTML5", "CSS3", "Node.js",
            "Python", "SQL", "REST APIs", "Git", "Docker",
        ],
        "secondary_skills": [
            "Next.js", "Express.js", "Flask", "PostgreSQL", "MongoDB", "Tailwind CSS",
            "GraphQL", "CI/CD", "Unit Testing", "AWS",
        ],
        "soft_skills": [
            "Communication", "Collaboration", "Adaptability", "Problem Solving",
            "Ownership", "Agile",
        ],
        "keywords": [
            "end-to-end development", "responsive ui", "backend integration",
            "state management", "authentication", "deployment pipeline",
        ],
        "sample_job_description": (
            "We are hiring a Full Stack Developer to build responsive web applications from database to UI. "
            "Required skills include JavaScript, TypeScript, React, HTML5, CSS3, Node.js or Python (Flask/Django), "
            "REST APIs, PostgreSQL or MongoDB, Git, and Docker. Experience with Next.js, testing, and CI/CD is a plus."
        ),
    },
    "ai-engineer": {
        "id": "ai-engineer",
        "title": "AI Engineer",
        "category": "Artificial Intelligence",
        "summary": "Architects intelligent NLP, computer vision, and generative AI pipelines integrated into production software.",
        "core_skills": [
            "Python", "Natural Language Processing", "spaCy", "PyTorch", "Transformers",
            "Scikit-learn", "Machine Learning", "Deep Learning", "REST APIs", "Docker", "Git",
        ],
        "secondary_skills": [
            "TensorFlow", "Hugging Face", "Vector Databases", "RAG", "FastAPI",
            "Flask", "ONNX", "MLOps", "Prompt Engineering", "SQL",
        ],
        "soft_skills": [
            "Research Mindset", "Problem Solving", "Communication", "Critical Thinking",
            "Collaboration", "Experimentation",
        ],
        "keywords": [
            "nlp pipeline", "model inference", "text embeddings", "evaluation metrics",
            "production deployment", "semantic search", "local inference",
        ],
        "sample_job_description": (
            "Seeking an AI Engineer to design and deploy applied machine learning and NLP systems. "
            "You will work with Python, spaCy, PyTorch, Hugging Face Transformers, Scikit-learn, "
            "and FastAPI/Flask to build text classification, embeddings, semantic search, and RAG pipelines, "
            "package services in Docker, and measure model quality rigorously."
        ),
    },
    "machine-learning-engineer": {
        "id": "machine-learning-engineer",
        "title": "Machine Learning Engineer",
        "category": "Artificial Intelligence & ML",
        "summary": "Develops, trains, validates, and productionizes ML models with reproducible feature pipelines and monitoring.",
        "core_skills": [
            "Python", "Scikit-learn", "PyTorch", "TensorFlow", "Machine Learning",
            "Feature Engineering", "Pandas", "NumPy", "SQL", "Docker", "Git",
        ],
        "secondary_skills": [
            "MLOps", "MLflow", "XGBoost", "LightGBM", "FastAPI", "Kubernetes",
            "CI/CD", "Deep Learning", "Model Evaluation", "Spark",
        ],
        "soft_skills": [
            "Analytical Thinking", "Problem Solving", "Collaboration", "Communication",
            "Attention to Detail", "Ownership",
        ],
        "keywords": [
            "feature engineering", "cross-validation", "hyperparameter tuning",
            "model serving", "mlops pipeline", "drift monitoring",
        ],
        "sample_job_description": (
            "We need a Machine Learning Engineer to build scalable training and inference pipelines. "
            "Strong proficiency in Python, Scikit-learn, PyTorch or TensorFlow, Pandas, NumPy, SQL, "
            "feature engineering, cross-validation, Docker, and MLOps workflows is expected."
        ),
    },
    "data-scientist": {
        "id": "data-scientist",
        "title": "Data Scientist",
        "category": "Data & Analytics",
        "summary": "Extracts predictive insights from complex datasets using statistical modeling, experimentation, and machine learning.",
        "core_skills": [
            "Python", "SQL", "Pandas", "NumPy", "Scikit-learn", "Machine Learning",
            "Statistics", "Data Visualization", "Feature Engineering", "Jupyter", "Git",
        ],
        "secondary_skills": [
            "R", "Matplotlib", "Seaborn", "Plotly", "A/B Testing", "Natural Language Processing",
            "Deep Learning", "Spark", "Tableau", "Power BI",
        ],
        "soft_skills": [
            "Storytelling", "Communication", "Critical Thinking", "Business Acumen",
            "Curiosity", "Collaboration",
        ],
        "keywords": [
            "statistical modeling", "hypothesis testing", "a/b testing",
            "exploratory data analysis", "predictive modeling", "stakeholder insights",
        ],
        "sample_job_description": (
            "Hiring a Data Scientist to turn raw data into predictive models and business decisions. "
            "Must have strong Python, SQL, Pandas, NumPy, Scikit-learn, statistics, A/B testing, "
            "exploratory data analysis, and data visualization skills, plus clear stakeholder storytelling."
        ),
    },
    "data-analyst": {
        "id": "data-analyst",
        "title": "Data Analyst",
        "category": "Data & Business Intelligence",
        "summary": "Transforms operational data into dashboards, KPI tracking, and actionable reports for product and business teams.",
        "core_skills": [
            "SQL", "Python", "Excel", "Pandas", "Data Visualization", "Power BI",
            "Tableau", "Statistics", "Data Cleaning", "Reporting",
        ],
        "secondary_skills": [
            "NumPy", "PostgreSQL", "MySQL", "Looker", "Matplotlib", "Seaborn",
            "ETL", "A/B Testing", "Git", "Google Analytics",
        ],
        "soft_skills": [
            "Communication", "Attention to Detail", "Storytelling", "Problem Solving",
            "Stakeholder Management", "Critical Thinking",
        ],
        "keywords": [
            "kpi dashboards", "data cleaning", "ad-hoc analysis", "business metrics",
            "sql queries", "executive reporting", "trend analysis",
        ],
        "sample_job_description": (
            "We are looking for a Data Analyst proficient in SQL, Excel, Python (Pandas), Power BI, "
            "or Tableau to clean datasets, monitor KPIs, build interactive dashboards, perform statistical "
            "trend analysis, and communicate clear recommendations to stakeholders."
        ),
    },
    "software-engineer": {
        "id": "software-engineer",
        "title": "Software Engineer",
        "category": "Core Engineering",
        "summary": "Solves complex systems and product engineering problems with strong algorithms, architecture, and testing.",
        "core_skills": [
            "Python", "Java", "C++", "Data Structures", "Algorithms", "SQL",
            "Git", "REST APIs", "Unit Testing", "Object-Oriented Programming", "System Design",
        ],
        "secondary_skills": [
            "TypeScript", "Go", "Docker", "Linux", "CI/CD", "Design Patterns",
            "PostgreSQL", "Microservices", "Cloud Computing", "Debugging",
        ],
        "soft_skills": [
            "Problem Solving", "Communication", "Collaboration", "Code Review",
            "Ownership", "Adaptability",
        ],
        "keywords": [
            "data structures", "system design", "code quality", "automated testing",
            "scalability", "software architecture", "agile delivery",
        ],
        "sample_job_description": (
            "Seeking a Software Engineer with strong computer science fundamentals in data structures, "
            "algorithms, system design, and OOP. Experience with Python, Java, or C++, SQL, REST APIs, "
            "Git, automated testing, Docker, and CI/CD in collaborative agile teams is required."
        ),
    },
    "web-developer": {
        "id": "web-developer",
        "title": "Web Developer",
        "category": "Frontend & Web",
        "summary": "Crafts accessible, fast, responsive web applications and interactive user interfaces.",
        "core_skills": [
            "HTML5", "CSS3", "JavaScript", "TypeScript", "React", "Responsive Design",
            "REST APIs", "Git", "Accessibility", "Web Performance",
        ],
        "secondary_skills": [
            "Next.js", "Vue.js", "Tailwind CSS", "Sass", "Node.js", "Webpack",
            "Vite", "Figma", "Unit Testing", "SEO",
        ],
        "soft_skills": [
            "Creativity", "Attention to Detail", "Communication", "Collaboration",
            "User Empathy", "Problem Solving",
        ],
        "keywords": [
            "cross-browser compatibility", "responsive layout", "core web vitals",
            "ui components", "semantic html", "accessibility",
        ],
        "sample_job_description": (
            "Looking for a Web Developer skilled in semantic HTML5, modern CSS3, JavaScript, TypeScript, "
            "and React to build responsive, accessible, high-performance web experiences. Familiarity with "
            "REST APIs, Git, Tailwind CSS, Vite, and Core Web Vitals optimization is highly valued."
        ),
    },
    "devops-engineer": {
        "id": "devops-engineer",
        "title": "DevOps Engineer",
        "category": "Cloud & Infrastructure",
        "summary": "Automates CI/CD pipelines, infrastructure as code, container orchestration, and production observability.",
        "core_skills": [
            "Linux", "Docker", "Kubernetes", "CI/CD", "AWS", "Terraform",
            "Git", "Python", "Bash", "Monitoring", "Networking",
        ],
        "secondary_skills": [
            "GitHub Actions", "Jenkins", "Ansible", "Azure", "GCP", "Prometheus",
            "Grafana", "Nginx", "Security", "Helm",
        ],
        "soft_skills": [
            "Incident Response", "Collaboration", "Communication", "Ownership",
            "Problem Solving", "Documentation",
        ],
        "keywords": [
            "infrastructure as code", "deployment automation", "container orchestration",
            "high availability", "observability", "zero-downtime",
        ],
        "sample_job_description": (
            "We are hiring a DevOps Engineer to automate build, test, and cloud deployment pipelines. "
            "Must have hands-on experience with Linux, Docker, Kubernetes, CI/CD (GitHub Actions or Jenkins), "
            "Terraform, AWS, Python or Bash scripting, Prometheus/Grafana monitoring, and security best practices."
        ),
    },
}


def list_target_roles() -> list[dict[str, Any]]:
    """Return all target job roles ordered for UI selectors."""
    return [
        {
            "id": role["id"],
            "title": role["title"],
            "category": role["category"],
            "summary": role["summary"],
            "core_skills": role["core_skills"],
            "secondary_skills": role["secondary_skills"],
            "sample_job_description": role["sample_job_description"],
        }
        for role in TARGET_ROLES.values()
    ]


def get_role_profile(role_id: str | None) -> dict[str, Any]:
    """Return a role profile by ID or title, defaulting to Software Engineer."""
    if role_id:
        normalized = role_id.strip().lower()
        if normalized in TARGET_ROLES:
            return TARGET_ROLES[normalized]
        for profile in TARGET_ROLES.values():
            if profile["title"].lower() == normalized:
                return profile
    return TARGET_ROLES["software-engineer"]
