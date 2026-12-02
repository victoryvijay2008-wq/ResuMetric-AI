"""Rule-based and spaCy PhraseMatcher skill extraction for technical and soft skills."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from spacy.matcher import PhraseMatcher

from analyzer.text_preprocessing import load_spacy_model

# Canonical technical skill -> (category, [aliases])
TECHNICAL_SKILLS_TAXONOMY: dict[str, tuple[str, list[str]]] = {
    # Programming Languages
    "Python": ("Programming Languages", ["python", "python3", "python 3"]),
    "Java": ("Programming Languages", ["java", "java 8", "java 11", "java 17", "java 21", "j2ee"]),
    "JavaScript": ("Programming Languages", ["javascript", "js", "es6", "ecmascript"]),
    "TypeScript": ("Programming Languages", ["typescript", "ts"]),
    "C++": ("Programming Languages", ["c++", "cpp"]),
    "C#": ("Programming Languages", ["c#", "csharp"]),
    "C": ("Programming Languages", ["c language"]),
    "Go": ("Programming Languages", ["golang", "go language"]),
    "Rust": ("Programming Languages", ["rust", "rustlang"]),
    "R": ("Programming Languages", ["r programming", "r language", "rstudio"]),
    "SQL": ("Programming Languages", ["sql", "t-sql", "pl/sql"]),
    "Bash": ("Programming Languages", ["bash", "shell scripting", "shell script", "zsh"]),
    "Scala": ("Programming Languages", ["scala"]),
    "Kotlin": ("Programming Languages", ["kotlin"]),
    "PHP": ("Programming Languages", ["php"]),

    # Web & Frontend
    "HTML5": ("Web & Frontend", ["html5", "html"]),
    "CSS3": ("Web & Frontend", ["css3", "css", "scss"]),
    "React": ("Web & Frontend", ["react", "react.js", "reactjs"]),
    "Next.js": ("Web & Frontend", ["next.js", "nextjs"]),
    "Vue.js": ("Web & Frontend", ["vue", "vue.js", "vuejs"]),
    "Angular": ("Web & Frontend", ["angular", "angularjs"]),
    "Tailwind CSS": ("Web & Frontend", ["tailwind", "tailwind css", "tailwindcss"]),
    "Sass": ("Web & Frontend", ["sass", "scss"]),
    "Responsive Design": ("Web & Frontend", ["responsive design", "responsive web design", "responsive layout", "mobile-first"]),
    "Accessibility": ("Web & Frontend", ["accessibility", "wcag", "a11y", "aria"]),
    "Web Performance": ("Web & Frontend", ["web performance", "core web vitals", "lighthouse"]),
    "SEO": ("Web & Frontend", ["seo", "search engine optimization"]),
    "Webpack": ("Web & Frontend", ["webpack"]),
    "Vite": ("Web & Frontend", ["vite"]),
    "Figma": ("Web & Frontend", ["figma"]),

    # Backend & Frameworks
    "Flask": ("Backend & APIs", ["flask"]),
    "Django": ("Backend & APIs", ["django", "django rest framework", "drf"]),
    "FastAPI": ("Backend & APIs", ["fastapi"]),
    "Spring Boot": ("Backend & APIs", ["spring boot", "springboot"]),
    "Spring": ("Backend & APIs", ["spring framework", "spring mvc", "spring data", "spring security"]),
    "Hibernate": ("Backend & APIs", ["hibernate", "jpa"]),
    "Node.js": ("Backend & APIs", ["node.js", "nodejs", "node js"]),
    "Express.js": ("Backend & APIs", ["express.js", "expressjs", "express js"]),
    "REST APIs": ("Backend & APIs", ["rest api", "rest apis", "restful api", "restful apis", "restful services", "restful"]),
    "GraphQL": ("Backend & APIs", ["graphql"]),
    "Microservices": ("Backend & APIs", ["microservices", "microservice architecture"]),
    "SQLAlchemy": ("Backend & APIs", ["sqlalchemy"]),
    "Asyncio": ("Backend & APIs", ["asyncio", "async/await"]),
    "Celery": ("Backend & APIs", ["celery"]),
    "Kafka": ("Backend & APIs", ["kafka", "apache kafka"]),
    ".NET": ("Backend & APIs", [".net", "asp.net", "dotnet"]),

    # AI, NLP & Data Science
    "Machine Learning": ("AI & Machine Learning", ["machine learning", "ml"]),
    "Deep Learning": ("AI & Machine Learning", ["deep learning", "neural networks", "cnn", "rnn", "lstm"]),
    "Natural Language Processing": ("AI & Machine Learning", ["natural language processing", "nlp", "text mining", "text classification"]),
    "spaCy": ("AI & Machine Learning", ["spacy"]),
    "Scikit-learn": ("AI & Machine Learning", ["scikit-learn", "scikit learn", "sklearn"]),
    "PyTorch": ("AI & Machine Learning", ["pytorch", "torch"]),
    "TensorFlow": ("AI & Machine Learning", ["tensorflow", "tf", "keras"]),
    "Transformers": ("AI & Machine Learning", ["transformers", "bert", "llm", "large language models"]),
    "Hugging Face": ("AI & Machine Learning", ["hugging face", "huggingface"]),
    "RAG": ("AI & Machine Learning", ["rag", "retrieval-augmented generation", "retrieval augmented generation"]),
    "Vector Databases": ("AI & Machine Learning", ["vector database", "vector databases", "faiss", "pinecone", "chromadb", "milvus", "qdrant"]),
    "Prompt Engineering": ("AI & Machine Learning", ["prompt engineering"]),
    "Feature Engineering": ("AI & Machine Learning", ["feature engineering", "feature selection"]),
    "Model Evaluation": ("AI & Machine Learning", ["model evaluation", "cross-validation", "cross validation", "hyperparameter tuning"]),
    "XGBoost": ("AI & Machine Learning", ["xgboost"]),
    "LightGBM": ("AI & Machine Learning", ["lightgbm"]),
    "MLOps": ("AI & Machine Learning", ["mlops"]),
    "MLflow": ("AI & Machine Learning", ["mlflow"]),
    "ONNX": ("AI & Machine Learning", ["onnx"]),
    "Pandas": ("Data & Analytics", ["pandas"]),
    "NumPy": ("Data & Analytics", ["numpy"]),
    "Statistics": ("Data & Analytics", ["statistics", "statistical analysis", "statistical modeling", "hypothesis testing", "probability"]),
    "Data Visualization": ("Data & Analytics", ["data visualization", "data visualisation", "dashboards"]),
    "Matplotlib": ("Data & Analytics", ["matplotlib"]),
    "Seaborn": ("Data & Analytics", ["seaborn"]),
    "Plotly": ("Data & Analytics", ["plotly", "chart.js"]),
    "Power BI": ("Data & Analytics", ["power bi", "powerbi"]),
    "Tableau": ("Data & Analytics", ["tableau"]),
    "Looker": ("Data & Analytics", ["looker"]),
    "Excel": ("Data & Analytics", ["excel", "microsoft excel", "pivot tables", "vlookup"]),
    "Data Cleaning": ("Data & Analytics", ["data cleaning", "data wrangling", "data preprocessing"]),
    "Reporting": ("Data & Analytics", ["reporting", "kpi reporting", "ad-hoc analysis", "business intelligence"]),
    "A/B Testing": ("Data & Analytics", ["a/b testing", "ab testing", "experimentation"]),
    "Jupyter": ("Data & Analytics", ["jupyter", "jupyter notebook", "jupyterlab"]),
    "ETL": ("Data & Analytics", ["etl", "elt", "data pipeline", "data pipelines"]),
    "Spark": ("Data & Analytics", ["spark", "apache spark", "pyspark"]),
    "Google Analytics": ("Data & Analytics", ["google analytics", "ga4"]),

    # Databases
    "PostgreSQL": ("Databases", ["postgresql", "postgres"]),
    "MySQL": ("Databases", ["mysql"]),
    "SQLite": ("Databases", ["sqlite", "sqlite3"]),
    "MongoDB": ("Databases", ["mongodb", "mongo"]),
    "Redis": ("Databases", ["redis"]),
    "Elasticsearch": ("Databases", ["elasticsearch", "elastic search"]),

    # DevOps, Cloud & Infrastructure
    "Git": ("DevOps & Cloud", ["git", "github", "gitlab", "bitbucket"]),
    "Docker": ("DevOps & Cloud", ["docker", "dockerfile", "docker compose", "docker-compose", "containers"]),
    "Kubernetes": ("DevOps & Cloud", ["kubernetes", "k8s"]),
    "CI/CD": ("DevOps & Cloud", ["ci/cd", "cicd", "continuous integration", "continuous deployment", "continuous delivery"]),
    "GitHub Actions": ("DevOps & Cloud", ["github actions"]),
    "Jenkins": ("DevOps & Cloud", ["jenkins"]),
    "AWS": ("DevOps & Cloud", ["aws", "amazon web services", "ec2", "s3", "lambda"]),
    "Azure": ("DevOps & Cloud", ["azure", "microsoft azure"]),
    "GCP": ("DevOps & Cloud", ["gcp", "google cloud", "google cloud platform"]),
    "Cloud Computing": ("DevOps & Cloud", ["cloud computing", "cloud infrastructure"]),
    "Terraform": ("DevOps & Cloud", ["terraform", "infrastructure as code", "iac"]),
    "Ansible": ("DevOps & Cloud", ["ansible"]),
    "Linux": ("DevOps & Cloud", ["linux", "ubuntu", "centos", "debian"]),
    "Monitoring": ("DevOps & Cloud", ["monitoring", "observability", "logging"]),
    "Prometheus": ("DevOps & Cloud", ["prometheus"]),
    "Grafana": ("DevOps & Cloud", ["grafana"]),
    "Nginx": ("DevOps & Cloud", ["nginx"]),
    "Networking": ("DevOps & Cloud", ["networking", "tcp/ip", "dns", "http", "load balancing"]),
    "Security": ("DevOps & Cloud", ["application security", "cybersecurity", "owasp", "oauth", "jwt", "tls", "ssl"]),
    "Helm": ("DevOps & Cloud", ["helm"]),

    # Engineering Practices & Testing
    "Pytest": ("Testing & Practices", ["pytest"]),
    "JUnit": ("Testing & Practices", ["junit"]),
    "Unit Testing": ("Testing & Practices", ["unit testing", "unit tests", "automated testing", "integration testing", "tdd"]),
    "Maven": ("Testing & Practices", ["maven"]),
    "Gradle": ("Testing & Practices", ["gradle"]),
    "Object-Oriented Programming": ("CS & Architecture", ["object-oriented programming", "object oriented programming", "oop"]),
    "Data Structures": ("CS & Architecture", ["data structures", "dsa"]),
    "Algorithms": ("CS & Architecture", ["algorithms", "algorithmic"]),
    "System Design": ("CS & Architecture", ["system design", "distributed systems", "scalability"]),
    "Design Patterns": ("CS & Architecture", ["design patterns"]),
    "Multithreading": ("CS & Architecture", ["multithreading", "concurrency", "concurrent programming"]),
    "Debugging": ("Testing & Practices", ["debugging", "troubleshooting", "root cause analysis"]),
}

# Canonical soft skill -> aliases
SOFT_SKILLS_TAXONOMY: dict[str, list[str]] = {
    "Communication": ["communication", "written communication", "verbal communication", "presentations"],
    "Collaboration": ["collaboration", "collaborative", "cross-functional", "team collaboration"],
    "Teamwork": ["teamwork", "team player"],
    "Problem Solving": ["problem solving", "problem-solving", "troubleshooting"],
    "Leadership": ["leadership", "mentoring", "mentorship", "tech lead", "led a team"],
    "Agile": ["agile", "scrum", "kanban", "sprint planning"],
    "Time Management": ["time management", "prioritization", "deadlines"],
    "Adaptability": ["adaptability", "adaptable", "fast learner"],
    "Critical Thinking": ["critical thinking", "analytical thinking", "analytical skills"],
    "Attention to Detail": ["attention to detail", "detail-oriented", "detail oriented"],
    "Storytelling": ["storytelling", "data storytelling", "stakeholder presentations"],
    "Stakeholder Management": ["stakeholder management", "stakeholders", "client communication"],
    "Ownership": ["ownership", "accountability", "self-motivated", "initiative"],
    "Code Review": ["code review", "code reviews", "peer review"],
    "Documentation": ["documentation", "technical writing"],
    "Creativity": ["creativity", "creative problem solving"],
    "User Empathy": ["user empathy", "user-centered", "ux mindset"],
    "Research Mindset": ["research", "literature review", "experimentation"],
    "Business Acumen": ["business acumen", "business impact", "kpi alignment"],
    "Incident Response": ["incident response", "on-call", "postmortem"],
    "Debugging": ["debugging", "root cause"],
    "Experimentation": ["experimentation", "iterative testing"],
    "Analytical Thinking": ["analytical thinking", "analytical"],
}

# Skills with special punctuation or short tokens handled via strict regex boundaries
SPECIAL_BOUNDARY_PATTERNS: dict[str, re.Pattern[str]] = {
    "C++": re.compile(r"(?<![A-Za-z0-9])c\+\+(?![A-Za-z0-9])", re.IGNORECASE),
    "C#": re.compile(r"(?<![A-Za-z0-9])c#(?![A-Za-z0-9])", re.IGNORECASE),
    ".NET": re.compile(r"(?<![A-Za-z0-9])(?:asp\.net|\.net)(?![A-Za-z0-9])", re.IGNORECASE),
    "C": re.compile(r"(?:(?<=[\s,|/(\[])|^)C(?=(?:[\s,|/)\]]|$))"),  # Case-sensitive standalone 'C'
    "R": re.compile(r"(?:(?<=[\s,|/(\[])|^)R(?=(?:[\s,|/)\]]|$))"),  # Case-sensitive standalone 'R'
    # Match 'Go' only when separated by list punctuation (not English prose like 'Go to ...')
    "Go": re.compile(r"(?:(?<=[:,|/(\[])\s*Go(?=(?:[\s,|/)\]]|$))|\bGo\s*(?=[,|/)]))"),
}


@dataclass
class ExtractedSkills:
    """Technical and soft skills extracted from text."""

    technical_skills: list[str] = field(default_factory=list)
    soft_skills: list[str] = field(default_factory=list)
    skills_by_category: dict[str, list[str]] = field(default_factory=dict)
    skill_mentions: dict[str, int] = field(default_factory=dict)

    @property
    def all_skills(self) -> list[str]:
        return self.technical_skills + self.soft_skills


@lru_cache(maxsize=2)
def _build_phrase_matchers(model_name: str = "en_core_web_sm") -> tuple[PhraseMatcher, PhraseMatcher]:
    """Build cached spaCy PhraseMatchers for technical and soft skills."""
    nlp, _ = load_spacy_model(model_name)

    tech_matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    for canonical, (_, aliases) in TECHNICAL_SKILLS_TAXONOMY.items():
        patterns = [nlp.make_doc(alias) for alias in aliases if alias not in {"c", "r", "go"}]
        if patterns:
            tech_matcher.add(canonical, patterns)

    soft_matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    for canonical, aliases in SOFT_SKILLS_TAXONOMY.items():
        patterns = [nlp.make_doc(alias) for alias in aliases]
        if patterns:
            soft_matcher.add(canonical, patterns)

    return tech_matcher, soft_matcher


def extract_skills(text: str, model_name: str = "en_core_web_sm") -> ExtractedSkills:
    """Extract canonical technical and soft skills using spaCy PhraseMatcher + boundary regex."""
    if not text or not text.strip():
        return ExtractedSkills()

    nlp, _ = load_spacy_model(model_name)
    tech_matcher, soft_matcher = _build_phrase_matchers(model_name)

    # Normalize slash separators slightly so "Python/SQL/Docker" tokenizes cleanly
    normalized_for_matcher = re.sub(r"(?<!ci)/(?!cd)", " / ", text, flags=re.IGNORECASE)
    doc = nlp(normalized_for_matcher[:150_000])

    tech_counts: dict[str, int] = {}
    soft_counts: dict[str, int] = {}

    for match_id, _start, _end in tech_matcher(doc):
        canonical = nlp.vocab.strings[match_id]
        tech_counts[canonical] = tech_counts.get(canonical, 0) + 1

    for match_id, _start, _end in soft_matcher(doc):
        canonical = nlp.vocab.strings[match_id]
        soft_counts[canonical] = soft_counts.get(canonical, 0) + 1

    # Check special-character and case-sensitive single-letter skills (C++, C#, .NET, C, R, Go)
    for canonical, pattern in SPECIAL_BOUNDARY_PATTERNS.items():
        matches = pattern.findall(text)
        if matches:
            # Guard against matching middle initial "C." or English phrases for C/R/Go unless skills context or exact match
            if canonical in {"C", "R", "Go"}:
                # Avoid matching "R&D" or "C." initial
                filtered = [m for m in matches if m]
                if filtered:
                    tech_counts[canonical] = tech_counts.get(canonical, 0) + len(filtered)
            else:
                tech_counts[canonical] = tech_counts.get(canonical, 0) + len(matches)

    # Also check regex word boundaries for dotted/hyphenated tokens that spaCy might split awkwardly
    extra_regex_checks = {
        "Node.js": r"\bnode\.?js\b",
        "Next.js": r"\bnext\.?js\b",
        "Vue.js": r"\bvue\.?js\b",
        "Express.js": r"\bexpress\.?js\b",
        "Scikit-learn": r"\bscikit[- ]?learn\b|\bsklearn\b",
        "CI/CD": r"\bci\s*/\s*cd\b|\bcicd\b",
        "A/B Testing": r"\ba\s*/\s*b\s+testing\b",
        "Power BI": r"\bpower\s*bi\b",
    }
    for canonical, pat in extra_regex_checks.items():
        found = re.findall(pat, text, flags=re.IGNORECASE)
        if found:
            tech_counts[canonical] = max(tech_counts.get(canonical, 0), len(found))

    technical_skills = sorted(tech_counts.keys(), key=lambda s: (-tech_counts[s], s.lower()))
    soft_skills = sorted(soft_counts.keys(), key=lambda s: (-soft_counts[s], s.lower()))

    skills_by_category: dict[str, list[str]] = {}
    for skill in technical_skills:
        category = TECHNICAL_SKILLS_TAXONOMY.get(skill, ("Other", []))[0]
        skills_by_category.setdefault(category, []).append(skill)
    if soft_skills:
        skills_by_category["Soft Skills"] = soft_skills

    merged_counts: dict[str, int] = {**tech_counts, **soft_counts}

    return ExtractedSkills(
        technical_skills=technical_skills,
        soft_skills=soft_skills,
        skills_by_category=skills_by_category,
        skill_mentions=merged_counts,
    )


def get_skill_category(skill: str) -> str:
    """Return the category name for a canonical skill."""
    if skill in TECHNICAL_SKILLS_TAXONOMY:
        return TECHNICAL_SKILLS_TAXONOMY[skill][0]
    if skill in SOFT_SKILLS_TAXONOMY:
        return "Soft Skills"
    return "Other"
