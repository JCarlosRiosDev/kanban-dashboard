from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute(
        "\nCREATE TABLE kanban.users (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tname TEXT NOT NULL, \n\temail TEXT NOT NULL, \n\tpassword_hash TEXT NOT NULL, \n\tverified_at TIMESTAMP WITH TIME ZONE, \n\tPRIMARY KEY (id), \n\tUNIQUE (email)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE kanban.attempts (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tbucket TEXT NOT NULL, \n\tcount INTEGER NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (bucket)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE kanban.sessions (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tuser_id UUID NOT NULL, \n\ttoken_digest TEXT NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\trevoked_at TIMESTAMP WITH TIME ZONE, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(user_id) REFERENCES kanban.users (id), \n\tUNIQUE (token_digest)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE kanban.account_tokens (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tuser_id UUID NOT NULL, \n\ttoken_digest TEXT NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tused_at TIMESTAMP WITH TIME ZONE, \n\tpurpose TEXT NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (purpose IN ('verify', 'reset')), \n\tFOREIGN KEY(user_id) REFERENCES kanban.users (id), \n\tUNIQUE (token_digest)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE kanban.boards (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tname TEXT NOT NULL, \n\tkind TEXT NOT NULL, \n\towner_id UUID NOT NULL, \n\trevision BIGINT DEFAULT '1' NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (kind IN ('personal', 'team')), \n\tFOREIGN KEY(owner_id) REFERENCES kanban.users (id)\n)\n\n"
    )
    op.execute(
        "CREATE UNIQUE INDEX personal_owner ON kanban.boards (owner_id) WHERE kind='personal'"
    )
    op.execute(
        "\nCREATE TABLE kanban.members (\n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tboard_id UUID NOT NULL, \n\tuser_id UUID NOT NULL, \n\tPRIMARY KEY (board_id, user_id), \n\tFOREIGN KEY(board_id) REFERENCES kanban.boards (id), \n\tFOREIGN KEY(user_id) REFERENCES kanban.users (id)\n)\n\n"
    )
    op.execute("CREATE INDEX by_user ON kanban.members (user_id)")
    op.execute(
        "\nCREATE TABLE kanban.invitations (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tboard_id UUID NOT NULL, \n\temail TEXT NOT NULL, \n\tinvited_by UUID NOT NULL, \n\tstatus TEXT DEFAULT 'pending' NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tresponded_at TIMESTAMP WITH TIME ZONE, \n\tdelivery TEXT DEFAULT 'queued' NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (status IN ('pending', 'accepted', 'rejected', 'revoked', 'expired')), \n\tCHECK (delivery IN ('queued', 'sent', 'failed')), \n\tFOREIGN KEY(board_id) REFERENCES kanban.boards (id), \n\tFOREIGN KEY(invited_by) REFERENCES kanban.users (id)\n)\n\n"
    )
    op.execute(
        "CREATE UNIQUE INDEX pending_email ON kanban.invitations (board_id, email) WHERE status='pending'"
    )
    op.execute("CREATE INDEX inbox ON kanban.invitations (email, status)")
    op.execute(
        "\nCREATE TABLE kanban.board_columns (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tboard_id UUID NOT NULL, \n\tname TEXT NOT NULL, \n\tposition INTEGER NOT NULL, \n\tis_done BOOLEAN DEFAULT false NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (position>=0), \n\tUNIQUE (board_id, position) DEFERRABLE INITIALLY DEFERRED, \n\tUNIQUE (board_id, id), \n\tFOREIGN KEY(board_id) REFERENCES kanban.boards (id)\n)\n\n"
    )
    op.execute(
        "CREATE UNIQUE INDEX final_column ON kanban.board_columns (board_id) WHERE is_done"
    )
    op.execute(
        "\nCREATE TABLE kanban.tasks (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tboard_id UUID NOT NULL, \n\tcolumn_id UUID, \n\ttitle TEXT NOT NULL, \n\tdescription TEXT DEFAULT '' NOT NULL, \n\tdue_date DATE, \n\tpriority TEXT DEFAULT 'medium' NOT NULL, \n\tassignee_id UUID, \n\tcreator_id UUID NOT NULL, \n\tposition INTEGER, \n\tarchived_at TIMESTAMP WITH TIME ZONE, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (priority IN ('low', 'medium', 'high')), \n\tCHECK (position>=0), \n\tUNIQUE (column_id, position) DEFERRABLE INITIALLY DEFERRED, \n\tFOREIGN KEY(board_id, column_id) REFERENCES kanban.board_columns (board_id, id), \n\tFOREIGN KEY(board_id, assignee_id) REFERENCES kanban.members (board_id, user_id), \n\tCHECK ((archived_at IS NULL)=(position IS NOT NULL) AND (archived_at IS NULL)=(column_id IS NOT NULL)), \n\tFOREIGN KEY(board_id) REFERENCES kanban.boards (id), \n\tFOREIGN KEY(creator_id) REFERENCES kanban.users (id)\n)\n\n"
    )
    op.execute("CREATE INDEX due ON kanban.tasks (board_id, due_date)")
    op.execute("CREATE INDEX assigned ON kanban.tasks (board_id, assignee_id)")
    op.execute(
        "\nCREATE TABLE kanban.subtasks (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\ttask_id UUID NOT NULL, \n\ttitle TEXT NOT NULL, \n\tcompleted BOOLEAN DEFAULT false NOT NULL, \n\tposition INTEGER NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (position>=0), \n\tUNIQUE (task_id, position) DEFERRABLE INITIALLY DEFERRED, \n\tFOREIGN KEY(task_id) REFERENCES kanban.tasks (id)\n)\n\n"
    )
    op.execute("GRANT USAGE ON SCHEMA kanban TO kanban_app")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.attempts TO kanban_app")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.users TO kanban_app")
    op.execute(
        "GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.account_tokens TO kanban_app"
    )
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.boards TO kanban_app")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.sessions TO kanban_app")
    op.execute(
        "GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.board_columns TO kanban_app"
    )
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.invitations TO kanban_app")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.members TO kanban_app")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.tasks TO kanban_app")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON kanban.subtasks TO kanban_app")
