from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '92dd1207f8a5'
down_revision: Union[str, Sequence[str], None] = 'ce19a83b4a69'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    taskstatus = sa.Enum(
        'opened', 'pending', 'in_progress', 'in_review', 'closed', 'cancelled',
        name='taskstatus',
    )
    userlevel = sa.Enum(
        'Junior', 'Middle', 'Senior', 'TeamLead',
        name='userlevel',
    )

    taskstatus.create(bind, checkfirst=True)
    userlevel.create(bind, checkfirst=True)

    op.alter_column('tasks', 'status', server_default=None)
    op.alter_column(
        'tasks',
        'status',
        existing_type=sa.VARCHAR(length=11),
        type_=taskstatus,
        existing_nullable=False,
        postgresql_using='status::text::taskstatus',
    )
    op.alter_column(
        'tasks',
        'status',
        server_default=sa.text("'opened'::taskstatus"),
    )

    op.alter_column('users', 'lvl', server_default=None)
    op.alter_column(
        'users',
        'lvl',
        existing_type=sa.VARCHAR(length=10),
        type_=userlevel,
        existing_nullable=False,
        postgresql_using='lvl::text::userlevel',
    )
    op.alter_column(
        'users',
        'lvl',
        server_default=sa.text("'Junior'::userlevel"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()

    op.alter_column('users', 'lvl', server_default=None)
    op.alter_column(
        'users',
        'lvl',
        existing_type=sa.Enum(
            'Junior', 'Middle', 'Senior', 'TeamLead',
            name='userlevel',
        ),
        type_=sa.VARCHAR(length=10),
        existing_nullable=False,
        postgresql_using='lvl::text',
    )
    op.alter_column(
        'users',
        'lvl',
        server_default=sa.text("'Junior'::character varying"),
    )

    op.alter_column('tasks', 'status', server_default=None)
    op.alter_column(
        'tasks',
        'status',
        existing_type=sa.Enum(
            'opened', 'pending', 'in_progress', 'in_review', 'closed', 'cancelled',
            name='taskstatus',
        ),
        type_=sa.VARCHAR(length=11),
        existing_nullable=False,
        postgresql_using='status::text',
    )
    op.alter_column(
        'tasks',
        'status',
        server_default=sa.text("'opened'::character varying"),
    )

    sa.Enum(name='userlevel').drop(bind, checkfirst=True)
    sa.Enum(name='taskstatus').drop(bind, checkfirst=True)