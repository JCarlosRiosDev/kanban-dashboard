"""Modelo relacional SQLAlchemy Core del esquema privado."""

import sqlalchemy as s

metadata = s.MetaData(schema="kanban")


def field(name, t=s.Text, optional=False, **kw):
    return s.Column(name, t, nullable=optional, **kw)


def ref(name, table, optional=False):
    return s.Column(
        name, s.UUID, s.ForeignKey("kanban." + table + ".id"), nullable=optional
    )


def table(name, *cols):
    return s.Table(
        name,
        metadata,
        *(
            []
            if name == "members"
            else [
                s.Column(
                    "id",
                    s.UUID,
                    primary_key=True,
                    server_default=s.text("gen_random_uuid()"),
                )
            ]
        ),
        field("created_at", instant, server_default=s.func.now()),
        *cols,
    )


def choice(name, values):
    return s.CheckConstraint(f"{name} IN {values}")


def ordered(parent, optional=False):
    return [
        field("position", s.Integer, optional),
        s.CheckConstraint("position>=0"),
        s.UniqueConstraint(parent, "position", deferrable=True, initially="DEFERRED"),
    ]


instant = s.DateTime(timezone=True)
users = table(
    "users",
    field("name"),
    field("email", unique=True),
    field("password_hash"),
    field("verified_at", instant, True),
)
for name, end in [("sessions", "revoked_at"), ("account_tokens", "used_at")]:
    table(
        name,
        ref("user_id", "users"),
        field("token_digest", unique=True),
        field("expires_at", instant),
        field(end, instant, True),
        *(
            [field("purpose"), choice("purpose", ("verify", "reset"))]
            if name == "account_tokens"
            else []
        ),
    )
table(
    "attempts",
    field("bucket", unique=True),
    field("count", s.Integer),
    field("expires_at", instant),
)
boards = table(
    "boards",
    field("name"),
    field("kind"),
    choice("kind", ("personal", "team")),
    ref("owner_id", "users"),
    field("revision", s.BigInteger, server_default="1"),
    s.Index(
        "personal_owner",
        "owner_id",
        unique=True,
        postgresql_where=s.text("kind='personal'"),
    ),
)
members = table(
    "members",
    ref("board_id", "boards"),
    ref("user_id", "users"),
    s.PrimaryKeyConstraint("board_id", "user_id"),
    s.Index("by_user", "user_id"),
)
invitations = table(
    "invitations",
    ref("board_id", "boards"),
    field("email"),
    ref("invited_by", "users"),
    field("status", server_default="pending"),
    choice("status", ("pending", "accepted", "rejected", "revoked", "expired")),
    field("expires_at", instant),
    field("responded_at", instant, True),
    field("delivery", server_default="queued"),
    choice("delivery", ("queued", "sent", "failed")),
    s.Index(
        "pending_email",
        "board_id",
        "email",
        unique=True,
        postgresql_where=s.text("status='pending'"),
    ),
    s.Index("inbox", "email", "status"),
)
columns = table(
    "board_columns",
    ref("board_id", "boards"),
    field("name"),
    *ordered("board_id"),
    field("is_done", s.Boolean, server_default=s.false()),
    s.UniqueConstraint("board_id", "id"),
    s.Index(
        "final_column", "board_id", unique=True, postgresql_where=s.text("is_done")
    ),
)
tasks = table(
    "tasks",
    ref("board_id", "boards"),
    field("column_id", s.UUID, True),
    field("title"),
    field("description", server_default=""),
    field("due_date", s.Date, True),
    field("priority", server_default="medium"),
    choice("priority", ("low", "medium", "high")),
    field("assignee_id", s.UUID, True),
    ref("creator_id", "users"),
    *ordered("column_id", True),
    field("archived_at", instant, True),
    field("updated_at", instant, server_default=s.func.now()),
    s.ForeignKeyConstraint(
        ["board_id", "column_id"],
        ["kanban.board_columns.board_id", "kanban.board_columns.id"],
    ),
    s.ForeignKeyConstraint(
        ["board_id", "assignee_id"],
        ["kanban.members.board_id", "kanban.members.user_id"],
    ),
    s.CheckConstraint(
        "(archived_at IS NULL)=(position IS NOT NULL) AND (archived_at IS NULL)=(column_id IS NOT NULL)"
    ),
    s.Index("assigned", "board_id", "assignee_id"),
    s.Index("due", "board_id", "due_date"),
)
subtasks = table(
    "subtasks",
    ref("task_id", "tasks"),
    field("title"),
    field("completed", s.Boolean, server_default=s.false()),
    *ordered("task_id"),
)
