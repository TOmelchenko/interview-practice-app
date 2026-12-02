"""Data-area roles, the technologies for each role, and interview levels."""

ROLES: dict[str, list[str]] = {
    "Data Engineer": [
        "Python",
        "SQL",
        "Apache Spark",
        "Apache Airflow",
        "Apache Kafka",
        "dbt",
        "Snowflake",
        "AWS (S3, Glue, Redshift)",
        "Data Modeling",
    ],
    "Database Developer": [
        "SQL",
        "PostgreSQL",
        "Microsoft SQL Server (T-SQL)",
        "Oracle (PL/SQL)",
        "MySQL",
        "Query Optimization",
        "Indexing",
        "Stored Procedures",
    ],
    "BI Developer": [
        "SQL",
        "Power BI",
        "DAX",
        "Tableau",
        "Looker",
        "Data Warehousing",
        "SSIS",
        "Dimensional Modeling",
    ],
    "Data Analyst": [
        "SQL",
        "Excel",
        "Python (pandas)",
        "Power BI",
        "Tableau",
        "Statistics",
        "A/B Testing",
    ],
    "Data Scientist": [
        "Python",
        "pandas",
        "scikit-learn",
        "Statistics",
        "Machine Learning",
        "SQL",
        "Deep Learning (PyTorch)",
        "Feature Engineering",
    ],
    "Analytics Engineer": [
        "SQL",
        "dbt",
        "Snowflake",
        "BigQuery",
        "Data Modeling",
        "Git",
        "Looker",
    ],
    "Data Architect": [
        "Data Modeling",
        "Data Warehousing",
        "Data Lakehouse",
        "Data Governance",
        "Cloud Architecture (AWS, Azure, GCP)",
        "SQL",
        "Apache Kafka",
    ],
    "ML Engineer": [
        "Python",
        "PyTorch",
        "TensorFlow",
        "MLOps",
        "Docker",
        "Kubernetes",
        "Model Deployment",
        "SQL",
    ],
}

LEVELS = ["Junior", "Middle", "Senior"]
DEFAULT_LEVEL = "Middle"


def get_roles() -> list[str]:
    return list(ROLES)


def get_technologies(role: str) -> list[str]:
    """Return the technologies for a role, or an empty list for an unknown role."""
    return list(ROLES.get(role, []))
