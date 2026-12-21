CREATE ROLE migrator LOGIN PASSWORD 'local_migrate';
CREATE ROLE kanban_app LOGIN PASSWORD 'local_app';
GRANT CREATE ON DATABASE kanban TO migrator;
