"""Curated skill taxonomy used by the rule-based extractor.

Maps a canonical skill name to the surface forms we accept for it.
Deliberately excludes ambiguous single words that are common English
(e.g. "go", "r", "express") to keep false positives low.
"""

SKILLS: dict[str, list[str]] = {
    # Languages
    "Python": ["python"],
    "JavaScript": ["javascript"],
    "TypeScript": ["typescript"],
    "Java": ["java"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp", "c sharp"],
    "Go": ["golang", "go language"],
    "Rust": ["rust"],
    "SQL": ["sql"],
    "Bash": ["bash", "shell scripting"],
    # Frontend
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Redux": ["redux"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "Tailwind CSS": ["tailwind", "tailwind css"],
    "Vite": ["vite"],
    "Recharts": ["recharts"],
    # Backend
    "Node.js": ["node.js", "nodejs", "node js"],
    "Express": ["express.js", "expressjs"],
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "Django": ["django"],
    "Spring Boot": ["spring boot", "springboot"],
    "REST APIs": ["rest api", "rest apis", "restful api", "restful apis"],
    "GraphQL": ["graphql"],
    "SQLAlchemy": ["sqlalchemy"],
    "Pydantic": ["pydantic"],
    "JWT": ["jwt", "json web token"],
    "OAuth": ["oauth", "oauth2"],
    # Data / ML / AI
    "Artificial Intelligence": ["artificial intelligence"],
    "Generative AI": ["generative ai", "genai", "gen ai"],
    "Computer Vision": ["computer vision"],
    "OpenCV": ["opencv"],
    "MediaPipe": ["mediapipe"],
    "Matplotlib": ["matplotlib"],
    "Jupyter": ["jupyter", "jupyter notebook"],
    "Machine Learning": ["machine learning"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "spaCy": ["spacy"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Hugging Face": ["hugging face", "huggingface", "transformers"],
    "Sentence Transformers": ["sentence transformers", "sentence-transformers"],
    "LangChain": ["langchain"],
    "LLMs": ["llm", "llms", "large language model", "large language models"],
    "OpenAI": ["openai", "gpt-4", "gpt-3"],
    "Gemini": ["gemini"],
    "pgvector": ["pgvector"],
    "Vector Search": ["vector search", "vector database", "semantic search"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    # Databases
    "PostgreSQL": ["postgresql", "postgres"],
    "MongoDB": ["mongodb", "mongo"],
    "MySQL": ["mysql"],
    "Redis": ["redis"],
    "SQLite": ["sqlite"],
    "Firebase": ["firebase"],
    "Supabase": ["supabase"],
    # DevOps / Cloud
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "GitHub Actions": ["github actions", "github action"],
    "CI/CD": ["ci/cd", "ci cd", "continuous integration", "continuous deployment"],
    "Linux": ["linux"],
    "Git": ["git"],
    "GitHub": ["github"],
    "Vercel": ["vercel"],
    "Render": ["render"],
    # Practices / CS fundamentals
    "Data Structures": ["data structures", "dsa"],
    "Algorithms": ["algorithms"],
    "System Design": ["system design"],
    "Operating Systems": ["operating systems", "operating system"],
    "Computer Networks": ["computer networks", "computer networking"],
    "DBMS": ["dbms", "database management systems"],
    "OOP": ["oop", "object oriented programming", "object-oriented programming"],
    "Microservices": ["microservices", "micro services"],
    "Agile": ["agile"],
    "Scrum": ["scrum"],
    "Unit Testing": ["unit testing", "pytest", "jest", "unit tests"],
    "Postman": ["postman"],
    "Figma": ["figma"],
}


# Skills whose lowercase form is a common English word. Matched with
# attr="ORTH" (exact, case-sensitive) so "express" (verb) never matches
# while "Express" (the framework) does.
CASE_SENSITIVE_SKILLS: dict[str, list[str]] = {
    "Express": ["Express", "Express.js", "ExpressJS"],
}


CATEGORIES: dict[str, list[str]] = {
    "Languages": [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "SQL", "Bash",
    ],
    "Frontend": [
        "React", "Next.js", "Redux", "HTML", "CSS", "Tailwind CSS", "Vite", "Recharts", "Figma",
    ],
    "Backend": [
        "Node.js", "Express", "FastAPI", "Flask", "Django", "Spring Boot", "REST APIs",
        "GraphQL", "SQLAlchemy", "Pydantic", "JWT", "OAuth", "Microservices",
    ],
    "AI & Data": [
        "Artificial Intelligence", "Generative AI", "Computer Vision", "OpenCV", "MediaPipe",
        "Matplotlib", "Jupyter", "Machine Learning", "Deep Learning", "NLP", "spaCy", "Pandas",
        "NumPy", "scikit-learn", "TensorFlow", "PyTorch", "Hugging Face", "Sentence Transformers",
        "LangChain", "LLMs", "OpenAI", "Gemini", "Vector Search", "Power BI", "Tableau",
    ],
    "Databases": [
        "PostgreSQL", "MongoDB", "MySQL", "Redis", "SQLite", "Firebase", "Supabase", "pgvector",
        "DBMS",
    ],
    "DevOps & Cloud": [
        "Docker", "Kubernetes", "AWS", "Azure", "GCP", "GitHub Actions", "CI/CD", "Linux",
        "Vercel", "Render",
    ],
    "CS Fundamentals": [
        "Data Structures", "Algorithms", "System Design", "Operating Systems",
        "Computer Networks", "OOP",
    ],
    "Tools & Practices": ["Git", "GitHub", "Agile", "Scrum", "Unit Testing", "Postman"],
}

CATEGORY_ORDER: list[str] = list(CATEGORIES)

SKILL_CATEGORY: dict[str, str] = {
    skill: category for category, skills in CATEGORIES.items() for skill in skills
}
