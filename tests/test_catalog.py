import pytest

from interview_app import catalog

REQUIRED_ROLES = [
    "Data Engineer",
    "Database Developer",
    "BI Developer",
    "Data Analyst",
    "Data Scientist",
    "Analytics Engineer",
    "Data Architect",
    "ML Engineer",
]


def test_all_required_roles_exist():
    for role in REQUIRED_ROLES:
        assert role in catalog.get_roles()


@pytest.mark.parametrize("role", REQUIRED_ROLES)
def test_each_role_has_at_least_five_technologies(role):
    assert len(catalog.get_technologies(role)) >= 5


def test_data_engineer_technologies():
    techs = catalog.get_technologies("Data Engineer")
    for tech in ["Python", "SQL", "Apache Spark", "Apache Airflow", "Apache Kafka", "dbt"]:
        assert tech in techs
    assert "Power BI" not in techs


def test_bi_developer_technologies():
    techs = catalog.get_technologies("BI Developer")
    for tech in ["SQL", "Power BI", "DAX", "Tableau", "Looker"]:
        assert tech in techs


def test_unknown_role_has_no_technologies():
    assert catalog.get_technologies("Astronaut") == []


def test_get_technologies_returns_a_copy():
    catalog.get_technologies("Data Engineer").append("Something")
    assert "Something" not in catalog.get_technologies("Data Engineer")


def test_levels_and_default():
    assert catalog.LEVELS == ["Junior", "Middle", "Senior"]
    assert catalog.DEFAULT_LEVEL == "Middle"
