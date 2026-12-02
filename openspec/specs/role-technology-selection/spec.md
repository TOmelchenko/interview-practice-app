# role-technology-selection Specification

## Purpose

Defines the catalog of data-area job roles and their technologies, and how the user selects one role and one or more technologies before a mock interview starts.

## Requirements

### Requirement: Role catalog
The system SHALL offer a fixed list of data-area roles. The list SHALL contain at least: Data Engineer, Database Developer, BI Developer, Data Analyst, Data Scientist, Analytics Engineer, Data Architect, and ML Engineer.

#### Scenario: User opens the app
- **WHEN** the user opens the app
- **THEN** the system shows a role selector that contains every role in the catalog

### Requirement: Role selection comes first
The system SHALL require the user to select a role before it shows the technology selector.

#### Scenario: No role selected
- **GIVEN** the user has not selected a role
- **WHEN** the page renders
- **THEN** the system does not show the technology selector and does not allow the interview to start

#### Scenario: Role selected
- **WHEN** the user selects a role
- **THEN** the system shows the technology selector for that role

### Requirement: Technologies depend on the role
The system SHALL show only the technologies that the catalog maps to the selected role. Each role SHALL have at least 5 technologies.

#### Scenario: Data Engineer technologies
- **WHEN** the user selects "Data Engineer"
- **THEN** the technology selector contains technologies such as Python, SQL, Apache Spark, Apache Airflow, Apache Kafka, and dbt
- **AND** it does not contain technologies that belong only to other roles, such as Power BI

#### Scenario: BI Developer technologies
- **WHEN** the user selects "BI Developer"
- **THEN** the technology selector contains technologies such as SQL, Power BI, DAX, Tableau, and Looker

### Requirement: Technology selection
The system SHALL let the user select one or more technologies for the selected role, and SHALL require at least one technology before the interview starts.

#### Scenario: No technology selected
- **GIVEN** a role is selected and no technology is selected
- **WHEN** the user tries to start the interview
- **THEN** the system does not start the interview and asks the user to select at least one technology

#### Scenario: Several technologies selected
- **WHEN** the user selects "SQL" and "Apache Spark" for "Data Engineer" and starts the interview
- **THEN** the interview covers both technologies

### Requirement: Role change clears technology selection
The system SHALL clear the selected technologies when the user changes the role.

#### Scenario: User changes role
- **GIVEN** the user selected "Data Engineer" and "Apache Spark"
- **WHEN** the user changes the role to "BI Developer"
- **THEN** no technology is selected and the selector shows only BI Developer technologies

### Requirement: Difficulty level
The system SHALL let the user select an interview level: Junior, Middle, or Senior. The default level SHALL be Middle.

#### Scenario: Default level
- **WHEN** the user opens the app
- **THEN** the level selector shows "Middle"
